"""Automated macro indicator draft generator with pre-check deduplication and 429 fallback."""

from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import signal
import sys
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Iterator, Literal

import requests
from pydantic import BaseModel, Field, ValidationError, field_validator

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT_DIR / "templates" / "macro_post.html"
REPORTED_PATH = ROOT_DIR / "data" / "reported_macro.json"
INDEX_DATA_PATH = ROOT_DIR / "data" / "posts_index.json"
POSTS_DIR = ROOT_DIR / "posts"

BASE_URL = "https://sentryradar.github.io/macro"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_FALLBACK_MODEL = "gemini-3.8-flash"
DEFAULT_FINAL_FALLBACK_MODEL = "gemini-3.5-flash-lite"

COUNTRY_LABELS: dict[str, str] = {
    "US": "미국 (US)",
    "KR": "한국 (KR)",
    "JP": "일본 (JP)",
    "CN": "중국 (CN)",
}

ALLOWED_OUTLETS: tuple[str, ...] = (
    "Reuters",
    "Bloomberg",
    "WSJ",
    "Wall Street Journal",
    "CNBC",
    "MarketWatch",
    "Financial Times",
    "FT",
    "AP",
    "Nikkei",
    "Yonhap",
    "연합뉴스",
    "닛케이",
    "FRED",
    "BLS",
    "BEA",
    "Fed",
    "ECOS",
    "한국은행",
    "KOSIS",
    "국가데이터처",
    "BOJ",
    "일본은행",
    "e-Stat",
    "NBS",
    "PBOC",
    "관세청",
)

BANNED_CORPORATE_TERMS: tuple[str, ...] = (
    "영업이익",
    "당기순이익",
    "어닝 서프라이즈",
    "컨센서스 상회 실적",
    "주가 리포트",
    "목표주가",
    "매수 의견",
    "투자의견",
)

MACRO_HEADLINE_KEYWORDS: tuple[str, ...] = (
    "cpi",
    "ppi",
    "pce",
    "gdp",
    "pmi",
    "ratingdog",
    "fed",
    "fomc",
    "boj",
    "tankan",
    "sakura",
    "pboc",
    "lpr",
    "nbs",
    "payroll",
    "unemployment",
    "jobless",
    "jolts",
    "inflation",
    "retail sales",
    "industrial production",
    "trade balance",
    "interest rate",
    "reverse repo",
    "물가",
    "금리",
    "고용",
    "실업",
    "수출",
    "무역수지",
    "경상수지",
    "단칸",
    "역레포",
)

FRED_TRIGGER_SERIES: tuple[tuple[str, str], ...] = (
    ("CPIAUCSL", "US CPI All Urban Consumers"),
    ("CPILFESL", "US Core CPI"),
    ("PCEPI", "US PCE Price Index"),
    ("PCEPILFE", "US Core PCE Price Index"),
    ("PPIFIS", "US Producer Price Index Final Demand"),
    ("PAYEMS", "US Non-Farm Payrolls"),
    ("UNRATE", "US Unemployment Rate U-3"),
    ("U6RATE", "US Broad Unemployment Rate U-6"),
    ("ICSA", "US Initial Jobless Claims"),
    ("JTSJOL", "US JOLTS Job Openings"),
    ("SAHMREALTIME", "US Sahm Rule Recession Indicator"),
    ("GDPC1", "US Real GDP"),
    ("GDPNOW", "Atlanta Fed GDPNow"),
    ("INDPRO", "US Industrial Production"),
    ("DGORDER", "US Durable Goods Orders"),
    ("RSAFS", "US Retail Sales"),
    ("UMCSENT", "University of Michigan Consumer Sentiment"),
    ("HOUST", "US Housing Starts"),
    ("MORTGAGE30US", "US 30-Year Fixed Mortgage Rate"),
    ("FEDFUNDS", "Effective Federal Funds Rate"),
    ("WALCL", "Federal Reserve Total Assets"),
    ("M2SL", "US M2 Money Stock"),
)

FRED_DAILY_CONTEXT_SERIES: tuple[tuple[str, str], ...] = (
    ("DGS2", "US 2-Year Treasury Yield"),
    ("DGS10", "US 10-Year Treasury Yield"),
    ("T10Y2Y", "US 10Y-2Y Treasury Spread"),
    ("BAMLH0A0HYM2", "ICE BofA US High Yield OAS"),
    ("SOFR", "Secured Overnight Financing Rate"),
)

ECOS_TRIGGER_SERIES: tuple[tuple[str, str, str, str], ...] = (
    ("722Y001", "M", "0101000", "한국은행 기준금리"),
    ("511Y002", "M", "FME", "소비자심리지수 (CCSI)"),
    ("404Y014", "M", "*AA", "생산자물가지수 (PPI)"),
    ("301Y013", "M", "000000", "경상수지"),
)

ECOS_DAILY_CONTEXT_SERIES: tuple[tuple[str, str, str, str], ...] = (
    ("817Y002", "D", "010200000", "국고채 3년물 금리"),
    ("817Y002", "D", "010210000", "국고채 10년물 금리"),
)

BANNED_SLOP_PHRASES: tuple[str, ...] = (
    "폭등할 것",
    "폭락할 것",
    "무조건",
    "확실시됩니다",
    "기대감이 커지고 있습니다",
    "주목해야 합니다",
    "눈여겨볼 만합니다",
)


class MetricFigure(BaseModel):
    """Structured numerical release card (Actual / Forecast / Previous)."""

    value: str = Field(..., min_length=1, max_length=40)
    note: str = Field(..., min_length=1, max_length=80)


class MarketReactionFact(BaseModel):
    """Strictly verified same-day market reaction snippets with numeric moves."""

    fx: str | None = Field(default=None, max_length=220)
    rates: str | None = Field(default=None, max_length=220)
    equities: str | None = Field(default=None, max_length=220)


class OfficialSourceItem(BaseModel):
    """Official release citation table row."""

    agency: str = Field(..., min_length=2, max_length=80)
    title: str = Field(..., min_length=3, max_length=180)
    url: str = Field(..., min_length=12, max_length=400)
    published_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("url")
    @classmethod
    def validate_https_url(cls, value: str) -> str:
        """Ensure official citation links use HTTP(S) URLs."""
        cleaned = value.strip()
        if not cleaned.startswith(("https://", "http://")):
            raise ValueError("Source URL must begin with https:// or http://")
        return cleaned


class MacroBriefItem(BaseModel):
    """Validated macro release briefing item emitted by Gemini."""

    release_id: str = Field(
        ...,
        pattern=r"^(US|KR|JP|CN)-[A-Z0-9-]{4,48}-\d{4}-\d{2}(-\d{2})?$",
    )
    country: Literal["US", "KR", "JP", "CN"]
    indicator_badge: str = Field(..., min_length=2, max_length=40)
    title: str = Field(..., min_length=6, max_length=140)
    excerpt: str = Field(..., min_length=15, max_length=220)
    published_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    agency: str = Field(..., min_length=2, max_length=80)
    frequency: str = Field(..., min_length=2, max_length=24)
    actual: MetricFigure
    forecast: MetricFigure
    previous: MetricFigure
    consensus_outlets: list[str] = Field(..., min_length=1, max_length=6)
    consensus_summary: str = Field(..., min_length=40, max_length=700)
    trend_and_base_effect: str = Field(..., min_length=40, max_length=700)
    market_reaction: MarketReactionFact | None = None
    sources: list[OfficialSourceItem] = Field(..., min_length=1, max_length=5)
    is_macro_indicator: bool = True


class MacroBatchResponse(BaseModel):
    """Top-level JSON container returned by Gemini."""

    items: list[MacroBriefItem] = Field(default_factory=list, max_length=8)


def resolve_model_chain() -> list[str]:
    """Read deduplicated 3-tier Gemini model fallback chain from env vars."""
    raw_models = [
        os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL,
        os.getenv("GEMINI_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL).strip()
        or DEFAULT_FALLBACK_MODEL,
        os.getenv("GEMINI_FINAL_FALLBACK_MODEL", DEFAULT_FINAL_FALLBACK_MODEL).strip()
        or DEFAULT_FINAL_FALLBACK_MODEL,
    ]
    chain: list[str] = []
    for model_name in raw_models:
        if model_name not in chain:
            chain.append(model_name)
    return chain


def parse_rss_pubdate(raw_date: str | None) -> datetime | None:
    """Parse RFC 2822 or ISO RSS timestamp into UTC datetime."""
    if not raw_date:
        return None
    cleaned = raw_date.strip()
    try:
        dt = parsedate_to_datetime(cleaned)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        pass
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def looks_like_macro_headline(title: str) -> bool:
    """Return True when headline relates to macro indicators rather than corporate earnings."""
    lowered = title.lower()
    if any(term in title for term in BANNED_CORPORATE_TERMS):
        return False
    if any(bad in lowered for bad in ("earnings", "q1 ", "q2 ", "q3 ", "q4 ", "stock ", "shares ")):
        if not any(macro in lowered for macro in ("cpi", "ppi", "gdp", "pmi", "fed", "inflation")):
            return False
    return any(kw in lowered for kw in MACRO_HEADLINE_KEYWORDS)


def fetch_fred_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Query FRED official API for recently updated US macro release series."""
    fred_key = os.getenv("FRED_API_KEY", "").strip()
    if not fred_key:
        return []
    candidates: list[dict[str, str]] = []
    cutoff_str = cutoff_dt.strftime("%Y-%m-%d")
    for series_id, label in FRED_TRIGGER_SERIES:
        try:
            resp = requests.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={
                    "series_id": series_id,
                    "api_key": fred_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": 2,
                },
                timeout=6,
            )
            if not resp.ok:
                continue
            obs = resp.json().get("observations", [])
            if not obs:
                continue
            latest = obs[0]
            obs_date = str(latest.get("date", ""))
            realtime_start = str(latest.get("realtime_start", ""))
            value = str(latest.get("value", ""))
            if not obs_date or value == ".":
                continue
            if realtime_start and realtime_start < cutoff_str and obs_date < cutoff_str:
                continue
            source_key = f"FRED:{series_id}:{obs_date}"
            if source_key in seen_sources:
                continue
            prev_val = str(obs[1].get("value", "")) if len(obs) > 1 else "N/A"
            candidates.append(
                {
                    "source_key": source_key,
                    "country": "US",
                    "agency": "FRED / US Official",
                    "title": f"{label} ({series_id})",
                    "url": f"https://fred.stlouisfed.org/series/{series_id}",
                    "published_date": realtime_start or obs_date,
                    "summary": f"최신 관측치={value} (기준일 {obs_date}), 직전치={prev_val}",
                }
            )
        except requests.RequestException:
            continue
    return candidates


def fetch_ecos_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Query Bank of Korea ECOS API for recent South Korean macro series."""
    ecos_key = os.getenv("ECOS_API_KEY", "").strip()
    if not ecos_key:
        return []
    candidates: list[dict[str, str]] = []
    now_utc = datetime.now(timezone.utc)
    month_end = now_utc.strftime("%Y%m")
    month_start = (now_utc - timedelta(days=90)).strftime("%Y%m")
    day_end = now_utc.strftime("%Y%m%d")
    day_start = cutoff_dt.strftime("%Y%m%d")

    for stat_code, cycle, item_code, label in ECOS_TRIGGER_SERIES:
        start_str = day_start if cycle == "D" else month_start
        end_str = day_end if cycle == "D" else month_end
        try:
            url = (
                f"https://ecos.bok.or.kr/api/StatisticSearch/{ecos_key}/json/kr/1/5/"
                f"{stat_code}/{cycle}/{start_str}/{end_str}/{item_code}"
            )
            resp = requests.get(url, timeout=6)
            if not resp.ok:
                continue
            rows = resp.json().get("StatisticSearch", {}).get("row", [])
            if not rows:
                continue
            last = rows[-1]
            time_val = str(last.get("TIME", ""))
            value = str(last.get("DATA_VALUE", ""))
            if not time_val or not value:
                continue
            source_key = f"ECOS:{stat_code}:{item_code}:{time_val}"
            if source_key in seen_sources:
                continue
            prev_val = str(rows[-2].get("DATA_VALUE", "")) if len(rows) > 1 else "N/A"
            pub_iso = (
                f"{time_val[:4]}-{time_val[4:6]}-{time_val[6:8]}"
                if len(time_val) == 8
                else now_utc.strftime("%Y-%m-%d")
            )
            candidates.append(
                {
                    "source_key": source_key,
                    "country": "KR",
                    "agency": "한국은행 ECOS",
                    "title": f"{label} ({stat_code})",
                    "url": "https://ecos.bok.or.kr/",
                    "published_date": pub_iso,
                    "summary": f"최신 수치={value} (기준시점 {time_val}), 직전치={prev_val}",
                }
            )
        except requests.RequestException:
            continue
    return candidates


def fetch_kosis_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Optional hook for KR 국가데이터처 KOSIS Open API updates when KOSIS_API_KEY is set."""
    kosis_key = os.getenv("KOSIS_API_KEY", "").strip()
    if not kosis_key:
        return []
    candidates: list[dict[str, str]] = []
    cutoff_ymd = cutoff_dt.strftime("%Y%m%d")
    try:
        resp = requests.get(
            "https://kosis.kr/openapi/statisticsList.do",
            params={
                "method": "getList",
                "apiKey": kosis_key,
                "vwCd": "MT_ZTITLE",
                "parentListId": "C",
                "format": "json",
                "jsonVD": "Y",
            },
            timeout=6,
        )
        if resp.ok and isinstance(resp.json(), list):
            for row in resp.json()[:5]:
                tbl_id = str(row.get("TBL_ID", "")).strip()
                tbl_nm = str(row.get("TBL_NM", "")).strip()
                send_de = str(row.get("SEND_DE", "")).strip()
                if not tbl_id or not tbl_nm or (send_de and send_de < cutoff_ymd):
                    continue
                source_key = f"KOSIS:{tbl_id}:{send_de or cutoff_ymd}"
                if source_key in seen_sources or not looks_like_macro_headline(tbl_nm):
                    continue
                pub_date = (
                    f"{send_de[:4]}-{send_de[4:6]}-{send_de[6:8]}"
                    if len(send_de) == 8
                    else datetime.now(timezone.utc).strftime("%Y-%m-%d")
                )
                candidates.append(
                    {
                        "source_key": source_key,
                        "country": "KR",
                        "agency": "국가데이터처 KOSIS",
                        "title": tbl_nm,
                        "url": "https://kosis.kr/",
                        "published_date": pub_date,
                        "summary": f"KOSIS 신규 갱신 통계표 ({tbl_id})",
                    }
                )
    except (requests.RequestException, ValueError):
        pass
    return candidates


def fetch_estat_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Optional hook for JP e-Stat official API updates when ESTAT_API_KEY is set."""
    estat_key = os.getenv("ESTAT_API_KEY", "").strip()
    if not estat_key:
        return []
    candidates: list[dict[str, str]] = []
    cutoff_date = cutoff_dt.strftime("%Y-%m-%d")
    try:
        resp = requests.get(
            "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsList",
            params={
                "appId": estat_key,
                "lang": "E",
                "searchWord": "Consumer Price Index OR Labour Force OR GDP",
                "limit": 5,
            },
            timeout=6,
        )
        if not resp.ok:
            return []
        tables = (
            resp.json()
            .get("GET_STATS_LIST", {})
            .get("DATALIST_INF", {})
            .get("TABLE_INF", [])
        )
        if isinstance(tables, dict):
            tables = [tables]
        for tbl in tables:
            stat_id = str(tbl.get("@id", "")).strip()
            updated = str(tbl.get("UPDATED_DATE", "")).strip()
            title_obj = tbl.get("TITLE", "")
            title = title_obj.get("$", "") if isinstance(title_obj, dict) else str(title_obj)
            if not stat_id or not title or (updated and updated < cutoff_date):
                continue
            source_key = f"ESTAT:{stat_id}:{updated}"
            if source_key in seen_sources:
                continue
            candidates.append(
                {
                    "source_key": source_key,
                    "country": "JP",
                    "agency": "일본 e-Stat",
                    "title": title,
                    "url": "https://www.e-stat.go.jp/en",
                    "published_date": updated or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "summary": f"e-Stat 공식 통계 갱신 ({stat_id})",
                }
            )
    except (requests.RequestException, ValueError):
        pass
    return candidates


def fetch_rss_candidates(
    target_country: str,
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Fetch official macro RSS and Tier-2 reputable media RSS candidates."""
    rss_feeds: list[tuple[str, str, str, bool]] = [
        ("US", "연준 (Fed)", "https://www.federalreserve.gov/feeds/press_monetary.xml", False),
        ("US", "미국 노동통계국 (BLS)", "https://www.bls.gov/feed/cpi.rss", False),
        ("US", "미국 노동통계국 (BLS)", "https://www.bls.gov/feed/empsit.rss", False),
        ("US", "미국 상무부 BEA", "https://apps.bea.gov/rss/rss.xml", False),
        ("JP", "일본은행 (BOJ)", "https://www.boj.or.jp/en/rss/whatsnew.xml", False),
        (
            "ALL",
            "CNBC Economy",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
            True,
        ),
        (
            "ALL",
            "MarketWatch Economy",
            "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
            True,
        ),
        ("ALL", "Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar", True),
    ]
    candidates: list[dict[str, str]] = []
    for feed_country, agency, feed_url, require_keyword in rss_feeds:
        if target_country != "ALL" and feed_country not in ("ALL", target_country):
            continue
        try:
            resp = requests.get(
                feed_url,
                headers={"User-Agent": "SentryRadarBot/1.0 (+https://sentryradar.github.io/)"},
                timeout=6,
            )
            if not resp.ok:
                continue
            root = ET.fromstring(resp.text)
            for item_el in root.findall(".//item")[:8]:
                title_el = item_el.find("title")
                link_el = item_el.find("link")
                pub_el = item_el.find("pubDate")
                desc_el = item_el.find("description")
                title = title_el.text.strip() if title_el is not None and title_el.text else ""
                link = link_el.text.strip() if link_el is not None and link_el.text else ""
                if not title or not link:
                    continue
                pub_dt = parse_rss_pubdate(pub_el.text if pub_el is not None else None)
                if pub_dt is not None and pub_dt < cutoff_dt:
                    continue
                if require_keyword and not looks_like_macro_headline(title):
                    continue
                source_key = f"RSS:{link}"
                if source_key in seen_sources:
                    continue
                desc = desc_el.text.strip() if desc_el is not None and desc_el.text else ""
                pub_iso = (
                    pub_dt.strftime("%Y-%m-%d")
                    if pub_dt is not None
                    else datetime.now(timezone.utc).strftime("%Y-%m-%d")
                )
                candidates.append(
                    {
                        "source_key": source_key,
                        "country": feed_country,
                        "agency": agency,
                        "title": title,
                        "url": link,
                        "published_date": pub_iso,
                        "summary": re.sub(r"<[^>]+>", " ", desc)[:280].strip(),
                    }
                )
        except (requests.RequestException, ET.ParseError):
            continue
    return candidates


def collect_macro_candidates(
    target_country: str,
    lookback_days: int,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Collect unseen macro release candidates across official APIs and RSS before Gemini."""
    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    candidates: list[dict[str, str]] = []
    if target_country in ("ALL", "US"):
        candidates.extend(fetch_fred_candidates(cutoff_dt, seen_sources))
    if target_country in ("ALL", "KR"):
        candidates.extend(fetch_ecos_candidates(cutoff_dt, seen_sources))
        candidates.extend(fetch_kosis_candidates(cutoff_dt, seen_sources))
    if target_country in ("ALL", "JP"):
        candidates.extend(fetch_estat_candidates(cutoff_dt, seen_sources))
    candidates.extend(fetch_rss_candidates(target_country, cutoff_dt, seen_sources))
    return candidates


def fetch_daily_market_context(target_country: str) -> str:
    """Fetch same-day US/KR yield benchmarks ONLY after a macro trigger fires."""
    lines: list[str] = []
    fred_key = os.getenv("FRED_API_KEY", "").strip()
    if fred_key and target_country in ("ALL", "US"):
        for series_id, label in FRED_DAILY_CONTEXT_SERIES:
            try:
                resp = requests.get(
                    "https://api.stlouisfed.org/fred/series/observations",
                    params={
                        "series_id": series_id,
                        "api_key": fred_key,
                        "file_type": "json",
                        "sort_order": "desc",
                        "limit": 1,
                    },
                    timeout=6,
                )
                if resp.ok:
                    obs = resp.json().get("observations", [])
                    if obs and str(obs[0].get("value", ".")) != ".":
                        lines.append(
                            f"[US Daily Benchmark] {label} ({series_id}): "
                            f"{obs[0].get('value')} (date={obs[0].get('date')})"
                        )
            except requests.RequestException:
                continue

    ecos_key = os.getenv("ECOS_API_KEY", "").strip()
    if ecos_key and target_country in ("ALL", "KR"):
        now_utc = datetime.now(timezone.utc)
        start_d = (now_utc - timedelta(days=7)).strftime("%Y%m%d")
        end_d = now_utc.strftime("%Y%m%d")
        for stat_code, cycle, item_code, label in ECOS_DAILY_CONTEXT_SERIES:
            try:
                url = (
                    f"https://ecos.bok.or.kr/api/StatisticSearch/{ecos_key}/json/kr/1/3/"
                    f"{stat_code}/{cycle}/{start_d}/{end_d}/{item_code}"
                )
                resp = requests.get(url, timeout=6)
                if resp.ok:
                    rows = resp.json().get("StatisticSearch", {}).get("row", [])
                    if rows:
                        last = rows[-1]
                        lines.append(
                            f"[KR Daily Benchmark] {label}: {last.get('DATA_VALUE')}% "
                            f"(TIME={last.get('TIME')})"
                        )
            except requests.RequestException:
                continue

    return "\n".join(lines) if lines else "없음"


def build_prompt(
    target_country: str,
    lookback_days: int,
    candidates: list[dict[str, str]],
    daily_context: str,
) -> str:
    """Build strict grounded prompt from pre-collected official API & RSS candidates."""
    country_scope = (
        "US, KR, JP, CN 전체"
        if target_country == "ALL"
        else f"{target_country} ({COUNTRY_LABELS[target_country]})"
    )
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cutoff_date = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime(
        "%Y-%m-%d"
    )
    candidates_json = json.dumps(candidates[:16], ensure_ascii=False, indent=2)
    return (
        f"오늘 날짜(UTC): {today_utc}. 탐색 대상 기간: {cutoff_date} ~ {today_utc}.\n"
        f"대상 국가 범위: {country_scope}.\n\n"
        "2026년 공식 기관·정책금리 기준 명칭:\n"
        "- 미국(US): Fed(FOMC), BLS, BEA, FRED, 인구조사국\n"
        "- 한국(KR): 한국은행 ECOS, 국가데이터처 KOSIS(구 통계청), 산업통상부(구 산업통상자원부), 재정경제부·기획예산처(구 기획재정부), 관세청\n"
        "- 일본(JP): 일본은행(BOJ), 총무성, 내각부, 경제산업성(METI), 재무성\n"
        "- 중국(CN): 국가통계국(NBS), 인민은행(PBOC — 익일물 역레포 금리 및 LPR), 해관총서(GACC), RatingDog China PMI(구 차이신 PMI)\n\n"
        "엄격한 작성 규칙 (Google Search 그라운딩 미사용):\n"
        "1. 아래 사전 수집된 후보 자료에 실제로 근거가 있는 공식 거시경제 지표만 작성하고, 후보에 없는 수치를 절대 추측하거나 지어내지 마십시오.\n"
        "2. 개별 기업 실적, 영업이익, 매출, 주가 리포트는 절대 포함하지 마십시오.\n"
        "3. 시장 예상치(forecast)가 후보 자료에 없으면 value='미집계', note='공식 API 직접 발표 기준'으로 표기하고, 당일 환율·금리·증시 변동 수치가 확인되지 않으면 market_reaction은 반드시 null로 두십시오.\n"
        "4. 외신 보도(Reuters·Bloomberg·WSJ·CNBC·MarketWatch·Nikkei 등)가 후보에 있으면 2곳 이상 공통 해석을 요약하고, 공식 기관(FRED·ECOS·KOSIS·e-Stat·BLS·Fed·BOJ) 발표만 확인된 경우에도 해당 1차 공식 발표 수치를 기준으로 객관적인 ~합니다/~입니다 체로 작성하십시오.\n"
        "5. release_id는 '[COUNTRY]-[AGENCY]-[INDICATOR]-[YYYY-MM]' 또는 '-[DD]' 영문 대문자/숫자/하이픈 형식으로 고정하십시오.\n"
        "6. 후보 자료 중 기사화할 만한 신규 공식 거시지표 발표가 없으면 items를 빈 배열 []로 반환하십시오.\n\n"
        f"사전 수집된 신규 후보 목록:\n{candidates_json}\n\n"
        f"당일 공식 금리·스프레드 참고 수치:\n{daily_context}\n"
    )


def extract_json_text(interaction: Any) -> str:
    """Extract JSON response text safely from a Gemini Interactions response."""
    direct = getattr(interaction, "output_text", None)
    if isinstance(direct, str) and direct.strip():
        raw = direct.strip()
    else:
        chunks: list[str] = []
        for output in getattr(interaction, "outputs", []) or []:
            text = getattr(output, "text", None)
            if isinstance(text, str) and text.strip():
                chunks.append(text.strip())
        raw = "\n".join(chunks).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
    return raw


def is_retryable_api_error(exc: Exception) -> bool:
    """Detect HTTP 429, 503 service unavailable, timeouts, or transient overload errors."""
    msg = str(exc).lower()
    markers = (
        "429",
        "503",
        "resource_exhausted",
        "rate limit",
        "quota",
        "service_unavailable",
        "high demand",
        "unavailable",
        "overloaded",
        "timeout",
        "timed out",
    )
    return any(marker in msg for marker in markers)


def is_rate_limit_error(exc: Exception) -> bool:
    """Detect HTTP 429 / quota limit specifically to allow short same-model retry."""
    msg = str(exc).lower()
    return any(m in msg for m in ("429", "resource_exhausted", "rate limit", "quota"))


@contextmanager
def _wall_clock_timeout(seconds: int) -> Iterator[None]:
    """Enforce a hard POSIX wall-clock cap around SDK calls with internal retries."""
    if not hasattr(signal, "SIGALRM"):
        yield
        return

    def _raise_timeout(_signum: int, _frame: Any) -> None:
        raise TimeoutError(f"Gemini call exceeded {seconds}s wall-clock timeout")

    prev_handler = signal.signal(signal.SIGALRM, _raise_timeout)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prev_handler)


def call_gemini_with_retry_and_fallback(
    client: Any,
    system_instruction: str,
    prompt: str,
    schema: dict[str, Any],
) -> str:
    """Call Gemini models with 75s wall-clock cap, fast 429 retry, and 3-tier fallback."""
    model_chain = resolve_model_chain()
    last_error: Exception | None = None

    for tier_idx, model_name in enumerate(model_chain):
        max_attempts = 2
        for attempt in range(1, max_attempts + 1):
            print(
                f"[Gemini] Requesting {model_name} (attempt {attempt}/{max_attempts})...",
                flush=True,
            )
            try:
                with _wall_clock_timeout(75):
                    interaction = client.interactions.create(
                        model=model_name,
                        system_instruction=system_instruction,
                        input=prompt,
                        response_format={
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": schema,
                        },
                        store=False,
                        timeout=45.0,
                    )
                return extract_json_text(interaction)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if not is_retryable_api_error(exc):
                    raise
                if is_rate_limit_error(exc) and attempt < max_attempts:
                    wait_sec = 3.0 + random.uniform(0.0, 0.5)
                    print(
                        f"[Retry] {model_name} hit 429/quota; waiting {wait_sec:.2f}s",
                        flush=True,
                    )
                    time.sleep(wait_sec)
                    continue
                if tier_idx + 1 < len(model_chain):
                    next_model = model_chain[tier_idx + 1]
                    print(
                        f"[Fallback] {model_name} unavailable/timed out; "
                        f"switching immediately to {next_model}",
                        flush=True,
                    )
                break

    if last_error is not None:
        raise last_error
    return ""


def has_verified_number(text: str | None) -> bool:
    """Return True when text contains at least one concrete numeric figure."""
    if not text:
        return False
    return bool(re.search(r"\d", text))


def has_valid_consensus_outlets(outlets: list[str]) -> bool:
    """Verify at least one allowed reputable media or official agency outlet is cited."""
    normalized = {
        outlet.strip().lower()
        for outlet in outlets
        if any(allowed.lower() in outlet.lower() for allowed in ALLOWED_OUTLETS)
    }
    return len(normalized) >= 1


def is_clean_macro_item(item: MacroBriefItem) -> bool:
    """Apply deterministic inclusion, anti-corporate, and anti-slop checks."""
    if not item.is_macro_indicator:
        return False
    if not has_valid_consensus_outlets(item.consensus_outlets):
        return False
    joined_text = " ".join(
        [
            item.title,
            item.excerpt,
            item.consensus_summary,
            item.trend_and_base_effect,
        ]
    )
    if any(term in joined_text for term in BANNED_CORPORATE_TERMS):
        return False
    if any(phrase in joined_text for phrase in BANNED_SLOP_PHRASES):
        return False
    return True


def build_market_reaction_html(reaction: MarketReactionFact | None) -> str:
    """Render verified same-day market reaction section or omit it completely."""
    if reaction is None:
        return ""
    cards: list[tuple[str, str]] = []
    if has_verified_number(reaction.fx):
        cards.append(("환율 (FX)", reaction.fx or ""))
    if has_verified_number(reaction.rates):
        cards.append(("금리 · 채권", reaction.rates or ""))
    if has_verified_number(reaction.equities):
        cards.append(("증시 (Equities)", reaction.equities or ""))

    if not cards:
        return ""

    card_html = "\n".join(
        [
            (
                '        <div class="impact-card">\n'
                f"          <h3>{html.escape(label)}</h3>\n"
                f"          <p>{html.escape(body)}</p>\n"
                "        </div>"
            )
            for label, body in cards
        ]
    )
    return (
        '      <h2>발표 직후 시장 반응 (팩트)</h2>\n'
        '      <div class="grid-3">\n'
        f"{card_html}\n"
        "      </div>\n"
    )


def build_source_rows_html(sources: list[OfficialSourceItem]) -> str:
    """Render official citation table rows with escaped labels and links."""
    rows: list[str] = []
    for src in sources:
        agency = html.escape(src.agency)
        title = html.escape(src.title)
        url = html.escape(src.url, quote=True)
        pub_date = html.escape(src.published_date)
        rows.append(
            "            <tr>\n"
            f"              <td>{agency}</td>\n"
            f'              <td><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a></td>\n'
            f'              <td class="num">{pub_date}</td>\n'
            "            </tr>"
        )
    return "\n".join(rows)


def render_macro_post_html(item: MacroBriefItem, slug: str) -> str:
    """Inject validated data into the locked macro post template."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    country_label = COUNTRY_LABELS[item.country]
    canonical_url = f"{BASE_URL}/posts/{slug}.html"
    market_section = build_market_reaction_html(item.market_reaction)
    source_rows = build_source_rows_html(item.sources)

    replacements = {
        "{{TITLE}}": html.escape(item.title),
        "{{META_DESCRIPTION}}": html.escape(item.excerpt),
        "{{CANONICAL_URL}}": html.escape(canonical_url, quote=True),
        "{{COUNTRY_LABEL}}": html.escape(country_label),
        "{{INDICATOR_BADGE}}": html.escape(item.indicator_badge),
        "{{PUBLISHED_DATE}}": html.escape(item.published_date),
        "{{AGENCY}}": html.escape(item.agency),
        "{{FREQUENCY}}": html.escape(item.frequency),
        "{{ACTUAL_VALUE}}": html.escape(item.actual.value),
        "{{ACTUAL_NOTE}}": html.escape(item.actual.note),
        "{{FORECAST_VALUE}}": html.escape(item.forecast.value),
        "{{FORECAST_NOTE}}": html.escape(item.forecast.note),
        "{{PREVIOUS_VALUE}}": html.escape(item.previous.value),
        "{{PREVIOUS_NOTE}}": html.escape(item.previous.note),
        "{{CONSENSUS_SUMMARY}}": html.escape(item.consensus_summary),
        "{{TREND_AND_BASE_EFFECT}}": html.escape(item.trend_and_base_effect),
        "{{MARKET_REACTION_SECTION}}": market_section,
        "{{SOURCE_ROWS}}": source_rows,
    }
    output = template
    for placeholder, value in replacements.items():
        output = output.replace(placeholder, value)
    return output


def slugify_release(item: MacroBriefItem) -> str:
    """Create a deterministic filename slug for a macro release."""
    date_part = item.published_date.replace("-", "")
    cleaned_id = re.sub(r"[^a-z0-9-]+", "-", item.release_id.lower()).strip("-")
    if cleaned_id.startswith(date_part):
        return cleaned_id
    return f"{date_part}-{cleaned_id}"


def load_reported() -> dict[str, Any]:
    """Load permanent duplicate tracking registry for macro indicators."""
    if not REPORTED_PATH.exists():
        return {"reported": {}, "seen_sources": {}}
    data = json.loads(REPORTED_PATH.read_text(encoding="utf-8"))
    data.setdefault("reported", {})
    data.setdefault("seen_sources", {})
    return data


def load_posts_index() -> dict[str, Any]:
    """Load structured macro archive metadata JSON."""
    if not INDEX_DATA_PATH.exists():
        return {"items": []}
    return json.loads(INDEX_DATA_PATH.read_text(encoding="utf-8"))


def strip_schema_constraints(node: Any) -> Any:
    """Recursively remove regex and length constraints to keep Gemini schemas compact."""
    if isinstance(node, dict):
        excluded = {"pattern", "minLength", "maxLength", "minItems", "maxItems"}
        return {
            key: strip_schema_constraints(value)
            for key, value in node.items()
            if key not in excluded
        }
    if isinstance(node, list):
        return [strip_schema_constraints(item) for item in node]
    return node


def request_gemini_macro_items(
    target_country: str,
    lookback_days: int,
    candidates: list[dict[str, str]],
) -> list[MacroBriefItem]:
    """Call Gemini without Google Search grounding using pre-collected macro candidates."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")

    from google import genai  # pylint: disable=import-outside-toplevel

    client = genai.Client(api_key=api_key)
    system_instruction = (
        "당신은 미국·한국·일본·중국 거시경제 공식 통계만 다루는 중립적 리서치 에디터입니다. "
        "모든 문장은 사실에 근거한 객관적 ~합니다/~입니다 체로만 작성하고, "
        "개별 기업 실적이나 근거 없는 가격 전망은 절대 생성하지 마십시오."
    )
    daily_context = fetch_daily_market_context(target_country)
    raw_json = call_gemini_with_retry_and_fallback(
        client=client,
        system_instruction=system_instruction,
        prompt=build_prompt(target_country, lookback_days, candidates, daily_context),
        schema=strip_schema_constraints(MacroBatchResponse.model_json_schema()),
    )
    if not raw_json:
        return []
    payload = json.loads(raw_json)
    raw_items = payload.get("items", []) if isinstance(payload, dict) else []
    if not isinstance(raw_items, list):
        return []

    validated_items: list[MacroBriefItem] = []
    for raw_item in raw_items:
        try:
            validated_items.append(MacroBriefItem.model_validate(raw_item))
        except ValidationError as exc:
            print(f"[SKIP invalid schema item] {exc}")
    return validated_items[:8]


def fixture_macro_items() -> list[MacroBriefItem]:
    """Provide deterministic fixture data for offline --dry-run-fixture tests."""
    return [
        MacroBriefItem(
            release_id="US-BLS-CPI-2026-12",
            country="US",
            indicator_badge="CPI · 물가",
            title="미국 2026년 12월 소비자물가지수(CPI) 발표 요약",
            excerpt="미 노동통계국(BLS) 12월 CPI는 전년비 2.7%를 기록해 시장 예상치에 부합했습니다.",
            published_date="2026-12-17",
            agency="미국 노동통계국 (BLS)",
            frequency="월간",
            actual=MetricFigure(value="2.7%", note="전년 동월 대비 / 전월비 +0.2%"),
            forecast=MetricFigure(value="2.7%", note="컨센서스 부합 (0.0%p)"),
            previous=MetricFigure(value="2.6%", note="수정 없음"),
            consensus_outlets=["Reuters", "Bloomberg", "CNBC"],
            consensus_summary=(
                "Reuters와 Bloomberg는 에너지 품목 둔화에도 주거비와 서비스 물가가 "
                "전체 상승 압력의 상당 부분을 유지했다고 해석했습니다. WSJ와 CNBC 역시 "
                "근원 CPI 흐름이 완만한 둔화 경로에서 크게 벗어나지 않았다고 정리했습니다."
            ),
            trend_and_base_effect=(
                "최근 6개월간 헤드라인 CPI는 2.5%~2.8% 구간에서 등락을 반복하고 있습니다. "
                "전년 동기 에너지 가격 하락분에 따른 기저효과가 일부 반영되며 전년비 수치가 "
                "소폭 높아졌으나, 월간 변동 폭 자체는 안정적인 범위에 머물렀습니다."
            ),
            market_reaction=None,
            sources=[
                OfficialSourceItem(
                    agency="미국 노동통계국 (BLS)",
                    title="Consumer Price Index Summary",
                    url="https://www.bls.gov/cpi/",
                    published_date="2026-12-17",
                )
            ],
            is_macro_indicator=True,
        )
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the macro draft script."""
    parser = argparse.ArgumentParser(description="Generate SentryRadar macro briefing drafts.")
    parser.add_argument(
        "--country",
        choices=["ALL", "US", "KR", "JP", "CN"],
        default="ALL",
        help="Target country filter.",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=3,
        help="Number of days to look back for official releases.",
    )
    parser.add_argument(
        "--dry-run-fixture",
        action="store_true",
        help="Run offline template/index verification with built-in fixture data.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Pre-check feeds, call Gemini only on new macro releases, and emit HTML drafts."""
    args = parse_args(argv)
    reported_payload = load_reported()
    reported_map: dict[str, Any] = reported_payload.setdefault("reported", {})
    seen_sources: dict[str, Any] = reported_payload.setdefault("seen_sources", {})

    if args.dry_run_fixture:
        candidates_to_record: list[dict[str, str]] = []
        macro_items = fixture_macro_items()
    else:
        raw_candidates = collect_macro_candidates(args.country, args.lookback_days, seen_sources)
        if not raw_candidates:
            print("No new macro candidates detected; skipping Gemini API call.")
            return 0
        candidates_to_record = raw_candidates
        macro_items = request_gemini_macro_items(args.country, args.lookback_days, raw_candidates)

    index_payload = load_posts_index()
    index_items: list[dict[str, Any]] = index_payload.setdefault("items", [])
    existing_urls = {str(entry.get("url", "")) for entry in index_items}

    created_count = 0
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    now_iso = datetime.now(timezone.utc).isoformat()

    for item in macro_items:
        if item.release_id in reported_map:
            print(f"[SKIP duplicate] {item.release_id}")
            continue
        if not is_clean_macro_item(item):
            print(f"[SKIP filtered] {item.release_id} did not pass macro quality guard")
            continue

        slug = slugify_release(item)
        rel_url = f"posts/{slug}.html"
        post_path = POSTS_DIR / f"{slug}.html"
        if rel_url in existing_urls or post_path.exists():
            print(f"[SKIP existing file] {rel_url}")
            continue

        rendered_html = render_macro_post_html(item, slug)
        post_path.write_text(rendered_html, encoding="utf-8")

        reported_map[item.release_id] = {
            "title": item.title,
            "country": item.country,
            "published_date": item.published_date,
            "url": rel_url,
            "recorded_at": now_iso,
        }
        index_items.insert(
            0,
            {
                "title": item.title,
                "url": rel_url,
                "date": item.published_date,
                "country": item.country,
                "indicator": item.indicator_badge,
                "excerpt": item.excerpt,
            },
        )
        existing_urls.add(rel_url)
        created_count += 1
        print(f"[CREATED] {rel_url}")

    if created_count > 0:
        for cand in candidates_to_record:
            seen_sources[cand["source_key"]] = now_iso
        REPORTED_PATH.write_text(
            json.dumps(reported_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        INDEX_DATA_PATH.write_text(
            json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    else:
        print("No new verified macro indicator posts created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
