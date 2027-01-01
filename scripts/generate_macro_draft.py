"""Automated card-first macro indicator generator with balanced 4-country feeds."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import signal
import sys
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Iterator, Literal
from urllib.parse import urlparse

import requests
from pydantic import BaseModel, Field, ValidationError, field_validator

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTED_PATH = ROOT_DIR / "data" / "reported_macro.json"
INDEX_DATA_PATH = ROOT_DIR / "data" / "posts_index.json"

DEFAULT_TRIAGE_MODEL = "gemini-3.5-flash-lite"
LEGACY_DRAFT_MODEL_CHAIN: tuple[str, ...] = (
    "gemini-4-hydrogen",
    "gemini-helium",
    "gemini-3.8-flash",
)
DEFAULT_GEMINI_MODEL = "gemma-4-31b-it"
DEFAULT_DRAFT_MODEL_CHAIN: tuple[str, ...] = (
    "gemma-4-31b-it",
    "gemini-4-hydrogen",
    "gemini-helium",
    "gemini-3.8-flash",
)
TRIAGE_CHUNK_SIZE = 80
DRAFT_MEGA_BATCH_SIZE = 35
DRAFT_GEMMA_BATCH_SIZE = 3
MIN_CALL_INTERVAL_SECONDS = 13.0
GEMMA_BACKFILL_CALL_INTERVAL_SECONDS = 65.0
MAX_RUN_SECONDS = 780

_LAST_MODEL_CALL_AT: dict[str, float] = {}

ATOM_NS = "{http://www.w3.org/2005/Atom}"
HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SentryRadarBot/1.0; +https://sentryradar.github.io/)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}
BROWSER_RSS_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
}


def _fetch_rss_with_retry(url: str, timeout: int = 10) -> requests.Response:
    """Fetch an RSS/Atom feed, retrying 403/429/503 with a standard browser User-Agent."""
    resp = requests.get(url, headers=HTTP_HEADERS, timeout=timeout)
    for wait_sec in (2.0, 5.0):
        if resp.status_code not in (403, 429, 503):
            break
        time.sleep(wait_sec)
        resp = requests.get(url, headers=BROWSER_RSS_HEADERS, timeout=timeout)
    return resp

COUNTRY_LABELS: dict[str, str] = {
    "KR": "한국 (KR)",
    "US": "미국 (US)",
    "EU": "유럽 (EU)",
    "JP": "일본 (JP)",
    "CN": "중국 (CN)",
}

TRUSTED_SOURCE_MARKERS: tuple[str, ...] = (
    "fed",
    "fomc",
    "bls",
    "bea",
    "fred",
    "ecos",
    "bok",
    "한국은행",
    "kosis",
    "국가데이터처",
    "boj",
    "일본은행",
    "e-stat",
    "nbs",
    "pboc",
    "관세청",
    "reuters",
    "bloomberg",
    "wsj",
    "wall street journal",
    "cnbc",
    "marketwatch",
    "financial times",
    "ft",
    "ap",
    "nikkei",
    "yonhap",
    "연합뉴스",
    "닛케이",
    "nhk",
    "japan times",
    "japantimes",
    "scmp",
    "south china morning post",
    "economic times",
    "economictimes.indiatimes.com",
    "livemint",
    "livemint.com",
    "meti",
    "총무성",
    "내각부",
    "재무성",
    "ecb",
    "eurostat",
    "euronews",
    "caixin",
    "caixinglobal",
    "财新",
    "stats.gov.cn",
    "pbc.gov.cn",
    "tagesschau",
    "le monde",
    "lemonde",
    "bbc",
    "cnn",
    "npr",
    "pbs",
    "kbs",
    "dw.com",
    "deutsche welle",
    "france 24",
    "france24",
    "cbc",
    "abc.net.au",
    "rthk",
    "xinhua",
    "news.cn",
    "cgtn",
)

PREVIEW_NEWS_MARKERS: tuple[str, ...] = (
    "발표 예정",
    "발표를 앞두고",
    "앞두고",
    "ahead of",
    "preview",
    "expected to release",
    "set to release",
    "due out",
    "upcoming",
    "eyes on",
    "what to expect",
)

BANNED_RUMOR_TERMS: tuple[str, ...] = (
    "찌라시",
    "루머",
    "풍문",
    "카더라",
    "미확인 소문",
    "unconfirmed rumor",
    "gossip",
    "affair",
    "scandal",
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
    "bok",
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
    "rate cut",
    "rate hike",
    "central bank",
    "reverse repo",
    "bank of korea",
    "china",
    "japan",
    "물가",
    "금리",
    "금통위",
    "기준금리",
    "한국은행",
    "연준",
    "고용",
    "실업",
    "수출",
    "무역수지",
    "경상수지",
    "단칸",
    "역레포",
    "日銀",
    "物価",
    "消費者物価",
    "金利",
    "利上げ",
    "利下げ",
    "短観",
    "貿易",
    "輸出",
    "輸入",
    "失業",
    "賃金",
    "景気",
    "鉱工業",
    "経常収支",
    "為替",
    "tokyo",
    "bank of japan",
    "yen",
    "beijing",
    "yuan",
    "seoul",
    "won",
    "treasury",
    "tariff",
    "housing",
    "sentiment",
    "manufacturing",
    "exports",
    "imports",
    "通胀",
    "物价",
    "消费者物价",
    "生产者物价",
    "制造业",
    "采购经理",
    "国内生产总值",
    "利率",
    "降息",
    "加息",
    "逆回购",
    "贸易",
    "出口",
    "进口",
    "零售",
    "失业",
    "inflation",
    "verbraucherpreise",
    "arbeitsmarkt",
    "arbeitslosen",
    "leitzins",
    "zinssatz",
    "konjunktur",
    "wirtschaftswachstum",
    "taux",
    "croissance",
    "chômage",
    "commerce extérieur",
)

FRED_TRIGGER_SERIES: tuple[tuple[str, str], ...] = (
    ("DFEDTARU", "US Federal Funds Target Range Upper Limit"),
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


MacroSector = Literal["물가", "고용", "금리", "성장", "소비", "무역", "부동산", "심리"]


def normalize_macro_sector(value: Any) -> MacroSector:
    """Normalize raw indicator tags or abbreviations into pure Korean sector labels."""
    text = str(value or "").strip()
    allowed: tuple[MacroSector, ...] = (
        "물가",
        "고용",
        "금리",
        "성장",
        "소비",
        "무역",
        "부동산",
        "심리",
    )
    if text in allowed:
        return text  # type: ignore[return-value]
    lowered = text.lower()
    if any(k in lowered for k in ("cpi", "ppi", "pce", "물가", "인플레", "cgpi", "sppi")):
        return "물가"
    if any(k in lowered for k in ("고용", "실업", "payroll", "nfp", "jolts", "임금", "청구", "job")):
        return "고용"
    if any(k in lowered for k in ("금리", "fed", "fomc", "bok", "금통위", "boj", "pboc", "lpr", "역레포", "콜금리", "수익률", "rate")):
        return "금리"
    if any(k in lowered for k in ("소비", "소매", "retail", "소득", "저축")):
        return "소비"
    if any(k in lowered for k in ("수출", "수입", "무역", "경상수지", "환율", "외환", "trade")):
        return "무역"
    if any(k in lowered for k in ("주택", "부동산", "전세", "착공", "미분양", "home", "housing")):
        return "부동산"
    if any(k in lowered for k in ("심리", "pmi", "tankan", "단칸", "신뢰", "선행", "사쿠라", "sentiment", "confidence")):
        return "심리"
    if any(k in lowered for k in ("gdp", "성장", "산업생산", "광공업", "공업부가가치", "production")):
        return "성장"
    return "성장"


class MacroBriefItem(BaseModel):
    """Validated compressed card-first macro release item emitted by Gemini."""

    release_id: str = Field(
        ...,
        pattern=r"^(US|KR|JP|CN|EU)-[A-Z0-9-]{4,48}-\d{4}-(\d{2}(-\d{2})?|Q[1-4])$",
    )
    country: Literal["US", "KR", "JP", "CN", "EU"]
    source_type: Literal["공식", "뉴스", "공식+뉴스"] = "공식"
    indicator_badge: MacroSector
    title: str = Field(..., min_length=6, max_length=120)
    original_title: str = Field(default="", max_length=160)
    published_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    impact: Literal["positive", "negative", "neutral"]
    figures: str = Field(default="", max_length=140)
    summary: str = Field(..., min_length=25, max_length=520)
    takeaway: str = Field(..., min_length=12, max_length=240)
    source_name: str = Field(..., min_length=2, max_length=60)
    candidate_index: int | None = None
    source_url: str = Field(default="", max_length=1000)
    forecast_source_name: str = Field(default="", max_length=60)
    forecast_candidate_index: int | None = None
    forecast_source_url: str = Field(default="", max_length=1000)
    is_macro_indicator: bool = True

    @field_validator("release_id", mode="before")
    @classmethod
    def normalize_release_id(cls, value: Any) -> str:
        """Normalize LLM-emitted release_id to uppercase alphanumeric hyphen format."""
        return re.sub(r"[^A-Z0-9-]+", "-", str(value).strip().upper()).strip("-")

    @field_validator("indicator_badge", mode="before")
    @classmethod
    def coerce_indicator_badge(cls, value: Any) -> MacroSector:
        """Map raw tags/abbreviations to pure Korean macro sector taxonomy."""
        return normalize_macro_sector(value)

    @field_validator("forecast_source_name", mode="before")
    @classmethod
    def coerce_forecast_source_name(cls, value: Any) -> str:
        """Normalize optional forecast outlet name to string."""
        return str(value or "").strip()[:60]

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str) -> str:
        """Validate primary official or trusted outlet URL uses HTTP(S) without whitespace/control chars."""
        cleaned = str(value or "").strip()
        if not cleaned.startswith(("https://", "http://")):
            raise ValueError("source_url must begin with https:// or http://")
        if re.search(r"[\s\x00-\x1f\x7f]", cleaned):
            raise ValueError("source_url must not contain whitespace or control characters")
        host = urlparse(cleaned).netloc.lower()
        if not host:
            raise ValueError("source_url must include a valid host")
        return cleaned

    @field_validator("forecast_source_url", mode="before")
    @classmethod
    def validate_forecast_source_url(cls, value: Any) -> str:
        """Validate optional consensus news URL uses HTTP(S) without whitespace/control chars."""
        cleaned = str(value or "").strip()
        if not cleaned:
            return ""
        if not cleaned.startswith(("https://", "http://")):
            return ""
        if re.search(r"[\s\x00-\x1f\x7f]", cleaned):
            return ""
        host = urlparse(cleaned).netloc.lower()
        return cleaned if host else ""


MACRO_TIER1_OFFICIAL_MARKERS: tuple[str, ...] = (
    "fed",
    "fomc",
    "bls",
    "bea",
    "fred",
    "ecos",
    "bok",
    "한국은행",
    "kosis",
    "국가데이터처",
    "boj",
    "일본은행",
    "e-stat",
    "nbs",
    "pboc",
    "관세청",
    "meti",
    "총무성",
    "내각부",
    "재무성",
    "ecb",
    "eurostat",
    "stats.gov.cn",
    "pbc.gov.cn",
)

MACRO_TIER2_WIRE_MARKERS: tuple[str, ...] = (
    "reuters",
    "bloomberg",
    "wsj",
    "wall street journal",
    "financial times",
    "ft.com",
    "ap news",
    "associated press",
    "afp",
    "agence france-presse",
    "nikkei",
    "닛케이",
    "yonhap",
    "연합뉴스",
    "yna.co.kr",
)

MACRO_TIER3_MEDIA_MARKERS: tuple[str, ...] = (
    "cnbc",
    "marketwatch",
    "barron's",
    "barrons",
    "the economist",
    "economist.com",
    "handelsblatt",
    "japan times",
    "japantimes",
    "nhk",
    "scmp",
    "south china morning post",
    "economic times",
    "economictimes.indiatimes.com",
    "livemint",
    "livemint.com",
    "euronews",
    "caixin",
    "caixinglobal",
    "财新",
    "tagesschau",
    "le monde",
    "lemonde",
    "bbc",
    "cnn",
    "npr",
    "pbs",
    "kbs",
    "한국경제",
    "hankyung",
    "매일경제",
    "mk.co.kr",
    "maeil business",
    "dw.com",
    "deutsche welle",
    "france 24",
    "france24",
    "cbc",
    "abc.net.au",
    "rthk",
    "xinhua",
    "news.cn",
    "cgtn",
)

FOREIGN_EDITION_SUBDOMAIN_PREFIXES: tuple[str, ...] = (
    "cn.",
    "jp.",
    "kr.",
    "zh.",
    "ar.",
    "es.",
    "ru.",
    "tw.",
    "hk.",
    "fr.",
    "sp.",
)

FOREIGN_EDITION_PATH_MARKERS: tuple[str, ...] = (
    "/zhongwen",
    "/korean",
    "/japanese",
    "/mundo",
    "/arabic",
    "/chinese",
    "/persian",
    "/hindi",
    "/russian",
)

FOREIGN_TRANSLATED_OUTLET_ALIASES: tuple[str, ...] = (
    "韓聯社",
    "韩联社",
    "路透社",
    "ロイター",
    "彭博",
    "ブルームバーグ",
    "华尔街日报",
    "金融时报",
    "ft中文网",
    "ftchinese",
)

WESTERN_GLOBAL_DOMAINS: tuple[str, ...] = (
    "reuters.com",
    "bloomberg.com",
    "wsj.com",
    "ft.com",
    "cnbc.com",
    "bbc.com",
    "bbc.co.uk",
    "cnn.com",
    "npr.org",
    "pbs.org",
    "dw.com",
    "france24.com",
)


def is_foreign_edition_source(url: str, source_name: str, publisher_url: str = "") -> bool:
    """Reject translated foreign-edition subdomains, paths, domains, and outlet aliases."""
    lowered_name = str(source_name or "").lower()
    if any(alias.lower() in lowered_name for alias in FOREIGN_TRANSLATED_OUTLET_ALIASES):
        return True
    if "yonhap" in lowered_name:
        return True
    for candidate_url in (publisher_url, url):
        if not candidate_url:
            continue
        parsed = urlparse(str(candidate_url))
        host = parsed.netloc.lower()
        path = parsed.path.lower()
        if "ftchinese.com" in host:
            return True
        if host.endswith("yna.co.kr") and host not in ("www.yna.co.kr", "yna.co.kr"):
            return True
        if any(host == dom or host.endswith(f".{dom}") for dom in WESTERN_GLOBAL_DOMAINS):
            if any(host.startswith(prefix) for prefix in FOREIGN_EDITION_SUBDOMAIN_PREFIXES):
                return True
            if any(marker in path for marker in FOREIGN_EDITION_PATH_MARKERS):
                return True
    return False


OFFICIAL_COMPANY_NAME_RULES: tuple[tuple[str, str], ...] = (
    (r"(?<![A-Za-z])(?:Nvidia|nVidia)(?![A-Za-z])", "NVIDIA"),
    (r"(?<![A-Za-z])ARM\s+Holdings(?![A-Za-z])", "Arm"),
    (r"(?<![A-Za-z])ARM(?![A-Za-z])", "Arm"),
    (r"(?<![A-Za-z])Open\s+AI(?![A-Za-z])", "OpenAI"),
    (r"(?<![A-Za-z])Deepseek(?![A-Za-z])", "DeepSeek"),
    (r"씨어스테크놀로지", "씨어스"),
    (r"현대차그룹", "현대자동차그룹"),
    (r"(?<![A-Za-z])Lunit(?![A-Za-z])", "루닛"),
    (r"(?<![A-Za-z])(?:VUNO|Vuno)(?![A-Za-z])", "뷰노"),
    (r"(?<![A-Za-z])AITRICS(?![A-Za-z])", "에이아이트릭스"),
    (r"(?<![A-Za-z])Sky\s*Labs(?![A-Za-z])", "스카이랩스"),
    (r"(?<![A-Za-z])Fanuc(?![A-Za-z])", "FANUC"),
    (r"(?<![A-Za-z])Kuka(?![A-Za-z])", "KUKA"),
    (r"(?<![A-Za-z])(?:Ubtech|UBTech)(?![A-Za-z])", "UBTECH"),
    (r"(?<![A-Za-z])Dji(?![A-Za-z])", "DJI"),
    (r"(?<![A-Za-z])Viz\s+AI(?![A-Za-z])", "Viz.ai"),
    (r"(?<![A-Za-z])Qure\s+AI(?![A-Za-z])", "Qure.ai"),
    (r"(?<![A-Za-z])Pony\s+AI(?![A-Za-z])", "Pony.ai"),
    (r"(?<![A-Za-z])Path\s+AI(?![A-Za-z])", "PathAI"),
    (r"(?<![A-Za-z])Concert\s+AI(?![A-Za-z])", "ConcertAI"),
    (r"(?<![A-Za-z])Heartflow(?![A-Za-z])", "HeartFlow"),
    (r"(?<![A-Za-z])Schrodinger(?![A-Za-z])", "Schrödinger"),
    (r"(?<![A-Za-z])Generate\s+Biomedicines(?![A-Za-z])", "Generate:Biomedicines"),
    (r"(?<![A-Za-z])InSilico\s+Medicine(?![A-Za-z])", "Insilico Medicine"),
)


def normalize_official_company_names(text: str) -> str:
    """Enforce official canonical company names across generated Korean copy."""
    out = str(text or "")
    if not out:
        return out
    for pattern, replacement in OFFICIAL_COMPANY_NAME_RULES:
        out = re.sub(pattern, replacement, out)
    return out


def is_korean_news_source(source_name: str, source_url: str = "") -> bool:
    """Return True if the article publisher or domain belongs to South Korea."""
    host = urlparse(str(source_url or "")).netloc.lower()
    if host.endswith(".kr"):
        return True
    name = str(source_name or "").strip()
    if re.search(r"[가-힣]", name):
        return True
    low = name.lower()
    return any(
        k in low
        for k in (
            "yonhap", "zdnet korea", "etnews", "hankyung", "mk.co.kr", "chosun",
            "joongang", "donga", "kbs", "mbc", "sbs", "bank of korea", "kosis", "mfds",
        )
    )


def strip_publisher_suffix(title: str, source_name: str = "", source_url: str = "") -> str:
    """Remove trailing Google News RSS suffixes and suppress Korean subtitles."""
    cleaned = str(title or "").strip()
    if not cleaned:
        return cleaned
    if is_korean_news_source(source_name, source_url) or re.search(r"[가-힣]", cleaned):
        return ""
    for sep in (" - ", " | ", " — ", " – "):
        if sep in cleaned:
            head, tail = cleaned.rsplit(sep, 1)
            tail_s = tail.strip()
            if not head.strip() or not tail_s:
                continue
            low_tail = tail_s.lower()
            src_low = str(source_name or "").strip().lower()
            is_known = (
                (src_low and (low_tail == src_low or src_low in low_tail or low_tail in src_low))
                or any(
                    k in low_tail
                    for k in (
                        "reuters", "bloomberg", "financial times", "wsj", "wall street journal",
                        "techcrunch", "the verge", "cnbc", "bbc", "cnn", "npr", "pbs", "dw",
                        "france 24", "scmp", "south china morning post", "caixin", "xinhua",
                        "cgtn", "nikkei", "nhk", "wired", "ars technica", "guardian", "verge",
                        "tom's hardware", "ee times", "stat news", "fierce", "nature", "nejm",
                        "연합뉴스", "전자신문", "zdnet", "kbs", ".com", ".co.kr", ".org", ".net",
                    )
                )
            )
            if is_known or (len(tail_s) <= 32 and len(tail_s.split()) <= 4 and sep == " - "):
                cleaned = head.strip()
                break
    return cleaned


def normalize_publisher_name(source_name: str, source_url: str = "") -> str:
    """Normalize foreign-script or regional publisher aliases into canonical outlet names."""
    cleaned = str(source_name or "").strip()
    host = urlparse(str(source_url or "")).netloc.lower()
    lowered = cleaned.lower()
    if host.endswith("yna.co.kr") or any(k in cleaned for k in ("韓聯社", "韩联社")) or "yonhap" in lowered:
        return "연합뉴스"
    if host.endswith("reuters.com") or any(k in cleaned for k in ("路透社", "ロイター", "로이터")):
        return "Reuters"
    if host.endswith("bloomberg.com") or any(k in cleaned for k in ("彭博", "ブルームバーグ", "블룸버그")):
        return "Bloomberg"
    if host.endswith("ft.com") or any(k in cleaned for k in ("金融时报", "フィナンシャル・タイムズ")):
        return "Financial Times"
    if host.endswith("wsj.com") or any(k in cleaned for k in ("华尔街日报", "ウォール・ストリート・ジャーナル")):
        return "WSJ"
    if host.endswith("nikkei.com") or any(k in cleaned for k in ("日经", "日本経済新聞")):
        return "Nikkei"
    if host.endswith("nhk.or.jp"):
        return "NHK"
    return cleaned


def classify_macro_source_tier(cand: dict[str, str]) -> str | None:
    """Classify macro candidate into tier1_official, tier2_wire, tier3_media, or None (< tier3 / foreign edition)."""
    source_key = str(cand.get("source_key", ""))
    if not source_key.startswith("RSS:"):
        return "tier1_official"
    agency = str(cand.get("agency", ""))
    url = str(cand.get("url", ""))
    publisher_url = str(cand.get("publisher_url", ""))
    if is_foreign_edition_source(url, agency, publisher_url=publisher_url):
        return None
    host = urlparse(url).netloc.lower()
    if host == "news.google.com" or host.endswith(".news.google.com"):
        pub_host = urlparse(publisher_url).netloc.lower() if publisher_url else ""
        if pub_host:
            pub_hint = f"{agency} {pub_host}".lower()
            if any(m in pub_hint for m in MACRO_TIER1_OFFICIAL_MARKERS):
                return "tier1_official"
            if any(m in pub_hint for m in MACRO_TIER2_WIRE_MARKERS):
                return "tier2_wire"
            if any(m in pub_hint for m in MACRO_TIER3_MEDIA_MARKERS):
                return "tier3_media"
            return None
        title_hint = f"{agency} {cand.get('title', '')}".lower()
        if any(m in title_hint for m in MACRO_TIER1_OFFICIAL_MARKERS):
            return "tier1_official"
        if any(m in title_hint for m in MACRO_TIER2_WIRE_MARKERS):
            return "tier2_wire"
        if any(m in title_hint for m in MACRO_TIER3_MEDIA_MARKERS):
            return "tier3_media"
        return None
    hint = f"{agency} {host}".lower()
    if any(m in hint for m in MACRO_TIER1_OFFICIAL_MARKERS):
        return "tier1_official"
    if any(m in hint for m in MACRO_TIER2_WIRE_MARKERS):
        return "tier2_wire"
    if any(m in hint for m in MACRO_TIER3_MEDIA_MARKERS):
        return "tier3_media"
    return None


def enforce_formal_korean_style(text: str) -> str:
    """Normalize plain-form Korean sentence endings into consistent '~습니다/~입니다' style."""
    cleaned = str(text or "").strip()
    if not cleaned:
        return cleaned

    # 1. Convert any Korean past-tense '~ㅆ다.' (jongseong index 20 == ㅆ) into '~ㅆ습니다.'
    def _replace_past_ss(match: re.Match[str]) -> str:
        syl = match.group(1)
        punct = match.group(2)
        code = ord(syl)
        if 0xAC00 <= code <= 0xD7A3 and (code - 0xAC00) % 28 == 20:
            return f"{syl}습니다{punct}"
        return match.group(0)

    cleaned = re.sub(r"([가-힣])다([.?!])", _replace_past_ss, cleaned)

    replacements: tuple[tuple[str, str], ...] = (
        (r"([가-힣])하고 있다([.?!])", r"\1하고 있습니다\2"),
        (r"([가-힣])되고 있다([.?!])", r"\1되고 있습니다\2"),
        (r"([가-힣])고 있다([.?!])", r"\1고 있습니다\2"),
        (r"수 있다([.?!])", r"수 있습니다\1"),
        (r"수 없다([.?!])", r"수 없습니다\1"),
        (r"([가-힣])된다([.?!])", r"\1됩니다\2"),
        (r"([가-힣])한다([.?!])", r"\1합니다\2"),
        (r"([가-힣])인다([.?!])", r"\1입니다\2"),
        (r"([가-힣])보인다([.?!])", r"\1보입니다\2"),
        (r"([가-힣])나타난다([.?!])", r"\1나타납니다\2"),
        (r"([가-힣])커진다([.?!])", r"\1커집니다\2"),
        (r"([가-힣])높아진다([.?!])", r"\1높아집니다\2"),
        (r"([가-힣])낮아진다([.?!])", r"\1낮아집니다\2"),
        (r"([가-힣])있다([.?!])", r"\1있습니다\2"),
        (r"([가-힣])없다([.?!])", r"\1없습니다\2"),
        (r"([가-힣])이다([.?!])", r"\1입니다\2"),
    )
    for pattern, repl in replacements:
        cleaned = re.sub(pattern, repl, cleaned)
    return cleaned


class TriageSelectionResponse(BaseModel):
    """Strict minimal JSON schema returned by Stage 1 Flash-Lite triage."""

    selected_indices: list[int] = Field(default_factory=list)


class QuotaExhaustedError(RuntimeError):
    """Raised when every configured Gemini model in the chain hit rate/quota limits."""


class MacroBatchResponse(BaseModel):
    """Top-level JSON container returned by Stage 2 Gemini drafting."""

    items: list[MacroBriefItem] = Field(default_factory=list, max_length=40)


class ForecastUpdateItem(BaseModel):
    """Consensus forecast backfill payload for an existing macro card."""

    release_id: str
    updated_figures: str = Field(..., min_length=3, max_length=140)
    forecast_source_name: str = Field(..., min_length=2, max_length=60)
    forecast_candidate_index: int | None = None
    forecast_source_url: str = Field(default="", max_length=1000)

    @field_validator("forecast_source_url")
    @classmethod
    def validate_update_forecast_url(cls, value: str) -> str:
        """Ensure backfill consensus URL uses HTTP(S) with a valid host and no whitespace/control chars."""
        cleaned = str(value or "").strip()
        if (
            not cleaned.startswith(("https://", "http://"))
            or re.search(r"[\s\x00-\x1f\x7f]", cleaned)
            or not urlparse(cleaned).netloc
        ):
            raise ValueError("forecast_source_url must be a valid HTTP(S) URL")
        return cleaned


class ForecastUpdateBatch(BaseModel):
    """Top-level JSON container for consensus forecast backfill updates."""

    updates: list[ForecastUpdateItem] = Field(default_factory=list, max_length=12)


def strip_schema_constraints(node: Any) -> Any:
    """Recursively strip regex and length limits to keep Gemini schema states compact."""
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


def resolve_triage_model() -> str:
    """Resolve Stage 1 triage model (default: gemini-3.5-flash-lite)."""
    return os.getenv("GEMINI_TRIAGE_MODEL", DEFAULT_TRIAGE_MODEL).strip() or DEFAULT_TRIAGE_MODEL


def resolve_model_chain() -> list[str]:
    """Resolve ordered Stage 2 fallback model chain from GEMINI_MODEL_CHAIN or GEMINI_MODEL."""
    chain_env = os.getenv("GEMINI_MODEL_CHAIN", "").strip()
    if chain_env:
        models = [m.strip() for m in chain_env.split(",") if m.strip()]
        if models:
            return models
    single_env = os.getenv("GEMINI_MODEL", "").strip()
    if single_env:
        return [single_env]
    return list(DEFAULT_DRAFT_MODEL_CHAIN)


def parse_rss_pubdate(raw_date: str | None) -> datetime | None:
    """Parse RFC 2822 or ISO RSS/Atom timestamp into UTC datetime."""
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


def looks_like_preview_headline(title: str) -> bool:
    """Reject preview/upcoming release articles that lack published actual figures."""
    lowered = title.lower()
    if any(marker in title or marker in lowered for marker in PREVIEW_NEWS_MARKERS):
        if not re.search(r"\d+(?:\.\d+)?\s*(?:%|bp|억|조|만)", title):
            return True
    return False


def looks_like_macro_headline(title: str) -> bool:
    """Return True when headline relates to macro indicators rather than corporate earnings or rumors."""
    lowered = title.lower()
    if looks_like_preview_headline(title):
        return False
    if any(term in title or term in lowered for term in BANNED_CORPORATE_TERMS + BANNED_RUMOR_TERMS):
        return False
    if any(bad in lowered for bad in ("earnings", "q1 ", "q2 ", "q3 ", "q4 ", "stock ", "shares ")):
        if not any(macro in lowered for macro in ("cpi", "ppi", "gdp", "pmi", "fed", "inflation", "rate")):
            return False
    return any(kw in lowered for kw in MACRO_HEADLINE_KEYWORDS)


def _month_bounds(target_month: str) -> tuple[str, str]:
    """Return inclusive start YYYY-MM-DD and exclusive next-month YYYY-MM-DD."""
    year, month = map(int, target_month.split("-"))
    start = f"{year:04d}-{month:02d}-01"
    if month == 12:
        end = f"{year + 1:04d}-01-01"
    else:
        end = f"{year:04d}-{month + 1:02d}-01"
    return start, end


def _date_range_5day_windows(start_date: str, end_date: str) -> list[tuple[str, str]]:
    """Split inclusive YYYY-MM-DD range into 5-day [cur, nxt) windows for Google News RSS."""
    start_d = date.fromisoformat(start_date)
    end_excl = date.fromisoformat(end_date) + timedelta(days=1)
    windows: list[tuple[str, str]] = []
    cur = start_d
    while cur < end_excl:
        nxt = min(cur + timedelta(days=5), end_excl)
        windows.append((cur.isoformat(), nxt.isoformat()))
        cur = nxt
    return windows


def _month_5day_windows(target_month: str) -> list[tuple[str, str]]:
    """Split YYYY-MM into 6 five-day windows to avoid Google News RSS 100-item cap."""
    start_s, next_month_s = _month_bounds(target_month)
    end_s = (date.fromisoformat(next_month_s) - timedelta(days=1)).isoformat()
    return _date_range_5day_windows(start_s, end_s)


def _validate_and_normalize_range(
    start_date: str,
    end_date: str,
    target_month: str,
    today_utc: date,
) -> tuple[str, str]:
    """Validate and normalize inclusive backfill date range."""
    s_raw = start_date.strip()
    e_raw = end_date.strip()
    if s_raw or e_raw:
        if not s_raw or not e_raw:
            raise ValueError("Both --start-date and --end-date must be provided together.")
        start_d = date.fromisoformat(s_raw)
        end_d = date.fromisoformat(e_raw)
        if start_d > end_d:
            raise ValueError(f"start_date ({s_raw}) must be <= end_date ({e_raw}).")
        if end_d > today_utc:
            print(f"[Range] Clamping end_date {end_d.isoformat()} -> {today_utc.isoformat()}", flush=True)
            end_d = today_utc
        span_days = (end_d - start_d).days + 1
        if span_days > 60:
            print(
                f"[Range Warning] {span_days} days requested (>60d); run may stop at budget_sec and resume on re-run.",
                flush=True,
            )
        return start_d.isoformat(), end_d.isoformat()
    if target_month:
        s_str, next_m_str = _month_bounds(target_month)
        end_d = min(date.fromisoformat(next_m_str) - timedelta(days=1), today_utc)
        return s_str, end_d.isoformat()
    return "", ""


def fetch_fred_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
    target_month: str = "",
    start_date: str = "",
    end_date: str = "",
    ignore_seen_cache: bool = False,
) -> list[dict[str, str]]:
    """Query FRED official API for recently updated US macro release series."""
    fred_key = os.getenv("FRED_API_KEY", "").strip()
    if not fred_key:
        return []
    candidates: list[dict[str, str]] = []
    cutoff_str = cutoff_dt.strftime("%Y-%m-%d")
    is_range = bool((start_date and end_date) or target_month)
    range_start, range_end = (
        (start_date, end_date)
        if (start_date and end_date)
        else (_month_bounds(target_month) if target_month else ("", ""))
    )
    for series_id, label in FRED_TRIGGER_SERIES:
        try:
            params: dict[str, Any] = {
                "series_id": series_id,
                "api_key": fred_key,
                "file_type": "json",
                "sort_order": "desc",
                "limit": 2,
            }
            if is_range:
                params["observation_start"] = range_start
                params["observation_end"] = range_end
            resp = requests.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params=params,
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
            if start_date and end_date:
                if obs_date < start_date or obs_date > end_date:
                    continue
            elif target_month:
                if not obs_date.startswith(target_month):
                    continue
            elif realtime_start and realtime_start < cutoff_str and obs_date < cutoff_str:
                continue
            source_key = f"FRED:{series_id}:{obs_date}"
            if not ignore_seen_cache and source_key in seen_sources:
                continue
            prev_val = str(obs[1].get("value", "")) if len(obs) > 1 else "N/A"
            candidates.append(
                {
                    "source_key": source_key,
                    "country": "US",
                    "agency": "FRED / US Official",
                    "title": f"{label} ({series_id})",
                    "url": f"https://fred.stlouisfed.org/series/{series_id}",
                    "published_date": obs_date if is_range else (realtime_start or obs_date),
                    "summary": f"최신 관측치={value} (기준일 {obs_date}), 직전치={prev_val}",
                }
            )
        except requests.RequestException:
            continue
    print(f"[Feed] FRED API: {len(candidates)} unseen US series", flush=True)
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
    print(f"[Feed] ECOS API: {len(candidates)} unseen KR series", flush=True)
    return candidates


def fetch_kosis_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Query KR 국가데이터처 KOSIS Open API updates when KOSIS_API_KEY is set."""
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
            for row in resp.json()[:8]:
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
    print(f"[Feed] KOSIS API: {len(candidates)} unseen KR tables", flush=True)
    return candidates


def fetch_estat_candidates(
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Query JP e-Stat official API updates when ESTAT_API_KEY is set."""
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
    print(f"[Feed] e-Stat API: {len(candidates)} unseen JP tables", flush=True)
    return candidates


def _extract_feed_entries(
    root: ET.Element,
) -> list[tuple[str, str, str | None, str, str, str]]:
    """Extract normalized (title, link, raw_date, desc, source_pub, source_url) tuples from RSS or Atom XML."""
    records: list[tuple[str, str, str | None, str, str, str]] = []
    rss_items = root.findall(".//item")
    if rss_items:
        for item_el in rss_items[:60]:
            title_el = item_el.find("title")
            link_el = item_el.find("link")
            pub_el = item_el.find("pubDate")
            desc_el = item_el.find("description")
            src_el = item_el.find("source")
            title = title_el.text.strip() if title_el is not None and title_el.text else ""
            link = link_el.text.strip() if link_el is not None and link_el.text else ""
            raw_date = pub_el.text if pub_el is not None else None
            desc = desc_el.text.strip() if desc_el is not None and desc_el.text else ""
            src_pub = src_el.text.strip() if src_el is not None and src_el.text else ""
            src_url = (src_el.get("url") or "").strip() if src_el is not None else ""
            records.append((title, link, raw_date, desc, src_pub, src_url))
        return records

    for entry_el in root.findall(f".//{ATOM_NS}entry")[:60]:
        title_el = entry_el.find(f"{ATOM_NS}title")
        pub_el = entry_el.find(f"{ATOM_NS}published")
        if pub_el is None:
            pub_el = entry_el.find(f"{ATOM_NS}updated")
        summary_el = entry_el.find(f"{ATOM_NS}summary")
        if summary_el is None:
            summary_el = entry_el.find(f"{ATOM_NS}content")
        link = ""
        for link_el in entry_el.findall(f"{ATOM_NS}link"):
            rel = (link_el.get("rel") or "alternate").lower()
            href = (link_el.get("href") or "").strip()
            if href and rel == "alternate":
                link = href
                break
            if href and not link:
                link = href
        title = title_el.text.strip() if title_el is not None and title_el.text else ""
        raw_date = pub_el.text if pub_el is not None else None
        desc = summary_el.text.strip() if summary_el is not None and summary_el.text else ""
        records.append((title, link, raw_date, desc, "", ""))
    return records


def infer_country_from_text(
    feed_country: str,
    title: str,
    url: str,
    summary: str,
) -> str | None:
    """Classify candidate strictly into US, KR, JP, or CN; return None for other regions."""
    if feed_country in ("US", "KR", "JP", "CN"):
        return feed_country
    text = f"{title} {url} {summary}".lower()
    jp_markers = (
        "japan",
        "boj",
        "bank of japan",
        "tokyo",
        "yen",
        "tankan",
        "nikkei",
        "japanese",
        "일본",
        "일본은행",
        "엔화",
        "도쿄",
        "단칸",
    )
    kr_markers = (
        "korea",
        "korean",
        "bok",
        "bank of korea",
        "seoul",
        "won",
        "kospi",
        "한국",
        "한국은행",
        "원화",
        "서울",
        "금통위",
    )
    cn_markers = (
        "china",
        "chinese",
        "pboc",
        "beijing",
        "yuan",
        "renminbi",
        "rmb",
        "cny",
        "nbs",
        "ratingdog",
        "scmp",
        "중국",
        "인민은행",
        "위안화",
        "베이징",
    )
    us_markers = (
        "u.s.",
        "us ",
        "united states",
        "fed",
        "fomc",
        "powell",
        "bls",
        "bea",
        "fred",
        "treasury",
        "american",
        "washington",
        "dollar",
        "미국",
        "연준",
        "달러",
    )
    eu_markers = (
        "eurozone",
        "euro area",
        "ecb",
        "european central bank",
        "eurostat",
        "lagarde",
        "germany",
        "france",
        "유로존",
        "유럽중앙은행",
        "독일",
        "프랑스",
    )
    if any(m in text for m in jp_markers):
        return "JP"
    if any(m in text for m in kr_markers):
        return "KR"
    if any(m in text for m in cn_markers):
        return "CN"
    if any(m in text for m in eu_markers):
        return "EU"
    if any(m in text for m in us_markers):
        return "US"
    return None


def fetch_rss_candidates(
    target_country: str,
    cutoff_dt: datetime,
    seen_sources: dict[str, Any],
) -> list[dict[str, str]]:
    """Fetch official macro RSS/Atom and trusted global/regional media feeds."""
    rss_feeds: list[tuple[str, str, str, bool]] = [
        ("US", "미국 상무부 BEA", "https://apps.bea.gov/rss/rss.xml", False),
        ("KR", "연합뉴스 경제", "https://www.yna.co.kr/rss/economy.xml", True),
        ("EU", "유럽중앙은행 (ECB)", "https://www.ecb.europa.eu/rss/press.html", False),
        (
            "EU",
            "Euronews Business",
            "https://news.google.com/rss/search?q=(ECB+OR+Eurozone+OR+inflation+OR+GDP)+site:euronews.com+when:3d&hl=en-US&gl=US&ceid=US:en",
            True,
        ),
        (
            "EU",
            "CNBC Europe Economy",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19794221",
            True,
        ),
        ("JP", "일본은행 (BOJ)", "https://www.boj.or.jp/en/rss/whatsnew.xml", False),
        ("JP", "일본은행 (BOJ) 통계", "https://www.boj.or.jp/en/rss/statistics.xml", False),
        ("JP", "NHK 경제", "https://www3.nhk.or.jp/rss/news/cat5.xml", True),
        ("JP", "The Japan Times", "https://www.japantimes.co.jp/feed/", True),
        ("CN", "SCMP China Economy", "https://www.scmp.com/rss/92/feed", True),
        (
            "CN",
            "Google News China Macro (zh-CN)",
            "https://news.google.com/rss/search?q=(%E4%B8%AD%E5%9B%BD%E7%BB%8F%E6%B5%8E+OR+CPI+OR+PMI+OR+GDP+OR+%E5%A4%AE%E8%A1%8C+OR+LPR)+(site:reuters.com+OR+site:caixin.com+OR+site:stats.gov.cn+OR+site:pbc.gov.cn)&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
            True,
        ),
        ("EU", "Tagesschau Wirtschaft", "https://www.tagesschau.de/wirtschaft/index~rss2.xml", True),
        ("EU", "Le Monde Économie", "https://www.lemonde.fr/economie/rss_full.xml", True),
        (
            "ALL",
            "CNBC Economy",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
            True,
        ),
        (
            "ALL",
            "CNBC Asia Economy",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19832390",
            True,
        ),
        (
            "ALL",
            "MarketWatch Economy",
            "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
            True,
        ),
        (
            "ALL",
            "Nikkei Asia",
            "https://news.google.com/rss/search?q=(BOJ+OR+PBOC+OR+BOK+OR+CPI+OR+GDP+OR+inflation+OR+rate)+site:asia.nikkei.com+when:3d&hl=en-US&gl=US&ceid=US:en",
            True,
        ),
        ("ALL", "BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", True),
    ]
    candidates: list[dict[str, str]] = []
    for feed_country, agency, feed_url, require_keyword in rss_feeds:
        if target_country != "ALL" and feed_country not in ("ALL", target_country):
            continue
        added_from_feed = 0
        try:
            resp = _fetch_rss_with_retry(feed_url, timeout=10)
            if not resp.ok:
                print(f"[Feed] {agency}: HTTP {resp.status_code}", flush=True)
                continue
            root = ET.fromstring(resp.text)
            for title, link, raw_date, desc, src_pub, src_url in _extract_feed_entries(root):
                if not title or not link:
                    continue
                pub_dt = parse_rss_pubdate(raw_date)
                if pub_dt is not None and pub_dt < cutoff_dt:
                    continue
                if require_keyword and not looks_like_macro_headline(title):
                    continue
                clean_desc = re.sub(r"<[^>]+>", " ", desc)[:280].strip()
                inferred_country = infer_country_from_text(feed_country, title, link, clean_desc)
                if inferred_country is None:
                    continue
                if target_country != "ALL" and inferred_country != target_country:
                    continue
                source_key = f"RSS:{link}"
                if source_key in seen_sources:
                    continue
                pub_iso = (
                    pub_dt.strftime("%Y-%m-%d")
                    if pub_dt is not None
                    else datetime.now(timezone.utc).strftime("%Y-%m-%d")
                )
                raw_agency = src_pub if src_pub else agency
                if is_foreign_edition_source(link, raw_agency, publisher_url=src_url):
                    continue
                candidates.append(
                    {
                        "source_key": source_key,
                        "country": inferred_country,
                        "agency": normalize_publisher_name(raw_agency, src_url if src_url else link),
                        "publisher_url": src_url,
                        "title": title,
                        "url": link,
                        "published_date": pub_iso,
                        "summary": clean_desc,
                    }
                )
                added_from_feed += 1
            print(f"[Feed] {agency}: {added_from_feed} unseen candidate(s)", flush=True)
        except (requests.RequestException, ET.ParseError) as exc:
            print(f"[Feed] {agency}: skipped ({exc})", flush=True)
            continue
    return candidates


def group_candidates_by_country(
    raw_candidates: list[dict[str, str]],
    target_country: str,
) -> dict[str, list[dict[str, str]]]:
    """Deduplicate and group candidates strictly into KR, US, EU, JP, and CN buckets."""
    allowed_countries = ("KR", "US", "EU", "JP", "CN") if target_country == "ALL" else (target_country,)
    sorted_all = sorted(
        raw_candidates,
        key=lambda item: item.get("published_date", ""),
        reverse=True,
    )
    grouped: dict[str, list[dict[str, str]]] = {c: [] for c in allowed_countries}
    seen_keys: set[str] = set()
    for cand in sorted_all:
        c_key = cand.get("country", "")
        s_key = cand.get("source_key", "")
        if c_key not in grouped or not s_key or s_key in seen_keys:
            continue
        seen_keys.add(s_key)
        grouped[c_key].append(cand)

    counts = {k: len(v) for k, v in grouped.items()}
    print(f"[Candidates] 4-country buckets={counts}", flush=True)
    return grouped


def fetch_month_google_news_candidates(
    target_country: str,
    target_month: str,
    seen_sources: dict[str, Any],
    start_date: str = "",
    end_date: str = "",
    ignore_seen_cache: bool = False,
) -> list[dict[str, str]]:
    """Query Google News 5-day date-range RSS windows for historical macro backfill."""
    import urllib.parse

    windows = (
        _date_range_5day_windows(start_date, end_date)
        if (start_date and end_date)
        else _month_5day_windows(target_month)
    )
    base_queries: list[tuple[str, str, str, str]] = [
        ("KR", "Google News KR Macro", "(한국은행 OR 기준금리 OR 소비자물가 OR 수출 OR GDP) (site:www.yna.co.kr OR site:bok.or.kr)", "hl=ko&gl=KR&ceid=KR:ko"),
        ("US", "Google News US Macro", "(Fed OR FOMC OR CPI OR PCE OR payrolls OR GDP) (site:reuters.com OR site:cnbc.com OR site:bls.gov OR site:bea.gov)", "hl=en-US&gl=US&ceid=US:en"),
        ("EU", "Google News EU Macro", "(ECB OR Eurostat OR inflation OR GDP OR Leitzins) (site:ecb.europa.eu OR site:euronews.com OR site:tagesschau.de OR site:lemonde.fr OR site:cnbc.com)", "hl=en-US&gl=US&ceid=US:en"),
        ("JP", "Google News JP Macro", "(BOJ OR 日銀 OR 消費者物価 OR GDP) (site:boj.or.jp OR site:nhk.or.jp OR site:japantimes.co.jp OR site:cnbc.com)", "hl=ja&gl=JP&ceid=JP:ja"),
        ("CN", "Google News CN Macro", "(PBOC OR CPI OR PMI OR GDP OR 央行 OR 通胀) (site:scmp.com OR site:caixin.com OR site:cnbc.com)", "hl=zh-CN&gl=CN&ceid=CN:zh-Hans"),
    ]
    candidates: list[dict[str, str]] = []
    batch_links: set[str] = set()
    for c_code, agency, base_q, locale in base_queries:
        if target_country != "ALL" and c_code != target_country:
            continue
        for w_start, w_end in windows:
            q = f"{base_q} after:{w_start} before:{w_end}"
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&{locale}"
            try:
                time.sleep(1.2)
                resp = _fetch_rss_with_retry(url, timeout=12)
                if not resp.ok:
                    print(f"[Backfill] {c_code} {w_start}..{w_end}: HTTP {resp.status_code}", flush=True)
                    continue
                root = ET.fromstring(resp.text)
                for title, link, raw_date, desc, src_pub, src_url in _extract_feed_entries(root):
                    if not title or not link or link in batch_links or not looks_like_macro_headline(title):
                        continue
                    pub_dt = parse_rss_pubdate(raw_date)
                    pub_iso = pub_dt.strftime("%Y-%m-%d") if pub_dt else w_start
                    if start_date and end_date:
                        if pub_iso < start_date or pub_iso > end_date:
                            continue
                    elif not pub_iso.startswith(target_month):
                        continue
                    source_key = f"RSS:{link}"
                    if not ignore_seen_cache and source_key in seen_sources:
                        continue
                    batch_links.add(link)
                    clean_desc = re.sub(r"<[^>]+>", " ", desc)[:280].strip()
                    candidates.append(
                        {
                            "source_key": source_key,
                            "country": c_code,
                            "agency": normalize_publisher_name(src_pub if src_pub else agency, src_url if src_url else link),
                            "publisher_url": src_url,
                            "title": title,
                            "url": link,
                            "published_date": pub_iso,
                            "summary": clean_desc or title,
                        }
                    )
            except (requests.RequestException, ET.ParseError):
                continue
    print(f"[Backfill] Google News {target_month} (6x5d): {len(candidates)} candidate(s)", flush=True)
    return candidates


def collect_macro_candidates(
    target_country: str,
    lookback_days: int,
    seen_sources: dict[str, Any],
    target_month: str = "",
    start_date: str = "",
    end_date: str = "",
    ignore_seen_cache: bool = False,
) -> dict[str, list[dict[str, str]]]:
    """Collect unseen macro candidates strictly grouped into KR, US, EU, JP, and CN."""
    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    raw_candidates: list[dict[str, str]] = []
    is_range_mode = bool((start_date and end_date) or target_month)
    if target_country in ("ALL", "US"):
        raw_candidates.extend(
            fetch_fred_candidates(
                cutoff_dt,
                seen_sources,
                target_month=target_month,
                start_date=start_date,
                end_date=end_date,
                ignore_seen_cache=ignore_seen_cache,
            )
        )
    if is_range_mode:
        raw_candidates.extend(
            fetch_month_google_news_candidates(
                target_country,
                target_month,
                seen_sources,
                start_date=start_date,
                end_date=end_date,
                ignore_seen_cache=ignore_seen_cache,
            )
        )
    else:
        if target_country in ("ALL", "KR"):
            raw_candidates.extend(fetch_ecos_candidates(cutoff_dt, seen_sources))
            raw_candidates.extend(fetch_kosis_candidates(cutoff_dt, seen_sources))
        if target_country in ("ALL", "JP"):
            raw_candidates.extend(fetch_estat_candidates(cutoff_dt, seen_sources))
        raw_candidates.extend(fetch_rss_candidates(target_country, cutoff_dt, seen_sources))
    if start_date and end_date:
        raw_candidates = [
            c
            for c in raw_candidates
            if start_date <= str(c.get("published_date", ""))[:10] <= end_date
        ]
    return group_candidates_by_country(raw_candidates, target_country)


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
        start_str = (now_utc - timedelta(days=14)).strftime("%Y%m%d")
        end_str = now_utc.strftime("%Y%m%d")
        for stat_code, cycle, item_code, label in ECOS_DAILY_CONTEXT_SERIES:
            try:
                url = (
                    f"https://ecos.bok.or.kr/api/StatisticSearch/{ecos_key}/json/kr/1/5/"
                    f"{stat_code}/{cycle}/{start_str}/{end_str}/{item_code}"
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


def build_triage_prompt(candidates: list[dict[str, str]]) -> str:
    """Build ultra-compact Stage 1 triage prompt for Gemini 3.5 Flash Lite (RSS news only)."""
    compact_candidates = [
        {
            "idx": idx,
            "country": item.get("country", ""),
            "date": item.get("published_date", ""),
            "source": item.get("agency", ""),
            "source_tier": item.get("source_tier", "tier3_media"),
            "title": item.get("title", ""),
            "snippet": str(item.get("summary", ""))[:200],
        }
        for idx, item in enumerate(candidates)
    ]
    candidates_json = json.dumps(compact_candidates, ensure_ascii=False, indent=2)
    return (
        '아래 KR/US/EU/JP/CN 거시경제 RSS 신규 후보 목록에서 카드 브리핑으로 작성할 가치가 있는 후보의 idx만 선별하여 '
        '{"selected_indices": [...]} 형식으로 반환하십시오.\n\n'
        "[1. 포함 기준 (Include)]\n"
        "- 대상 국가: 한국(KR), 미국(US), 유럽(EU), 일본(JP), 중국(CN)\n"
        "- 주제: 이미 발표·확정된 공식 거시지표 결과(물가 CPI/PPI/PCE, 고용·실업률, GDP·성장, PMI, 무역·수출입, 소비·소매판매, 산업생산, 주택·부동산), "
        "중앙은행(Fed/FOMC, 한국은행, BOJ, ECB, PBOC) 통화정책 결정·의사록·공식 발언, 주요 관세·재정·환율 정책 발표\n"
        "- 단독 보도나 단일 매체 기사라도 확정된 공식 거시지표·정책 발표라면 반드시 선택하십시오. 화제성(중복 보도 수)은 선택 기준이 아닙니다.\n\n"
        "[2. 제외 기준 (Exclude)]\n"
        '- 발표 전 예고·전망 기사 ("발표를 앞두고", "발표 예정", "ahead of", "preview", "what to expect", "eyes on" 등)\n'
        "- 개별 기업 실적, 영업이익, 매출, 목표주가, 투자의견, 종목 리포트\n"
        "- 미확인 루머, 가십, 근거 없는 시장 전망 칼럼, 단순 시황 스케치\n\n"
        "[3. 동일 사건 중복 제거 및 출처 신뢰도 우선순위]\n"
        "- 여러 후보가 동일한 지표 발표 또는 정책 결정을 다루는 경우, 반드시 가장 권위 있는 출처 딱 1건만 선택하십시오.\n"
        "- 출처 신뢰도 우선순위: tier1_official(중앙은행·통계청 공식 발표) > tier2_wire(Reuters·Bloomberg·WSJ·FT·연합뉴스·Nikkei·NHK 등 1차 통신사/경제지) > tier3_media(CNBC·MarketWatch·SCMP·Le Monde·Tagesschau 등 경제/지역 주요지)\n"
        "- tier3_media 미만의 출처(비공식 블로그·커뮤니티·미검증 매체 등)는 반드시 제외하십시오.\n"
        "- 같은 등급 내에서는 실제 발표 수치와 시장 예상치(컨센서스)가 함께 명시된 기사를 우선 선택하십시오.\n\n"
        "[4. 출력 규칙]\n"
        '- 기준에 맞는 확정 거시경제 뉴스가 없으면 {"selected_indices": []}를 반환하십시오.\n'
        "- 입력 목록에 존재하는 idx 정수만 중복 없이 오름차순으로 반환하십시오.\n\n"
        f"[신규 RSS 후보 목록]\n{candidates_json}\n"
    )


def build_prompt(
    target_country: str,
    lookback_days: int,
    candidates: list[dict[str, str]],
    daily_context: str,
    target_month: str = "",
    start_date: str = "",
    end_date: str = "",
) -> str:
    """Build strict grounded Stage 2 prompt for unified mega-batch macro briefings."""
    country_scope = (
        "US, KR, EU, JP, CN 전체"
        if target_country == "ALL"
        else f"{target_country} ({COUNTRY_LABELS[target_country]})"
    )
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if start_date and end_date:
        period_line = (
            f"오늘 날짜(UTC): {today_utc}. 일회성 기간 백필 대상 기간: {start_date} ~ {end_date} "
            "(일회성 기간 백필 모드이므로 오늘 날짜가 아닌 해당 기간의 후보를 모두 정상 평가하십시오.).\n"
        )
    elif target_month:
        start_str, next_month_str = _month_bounds(target_month)
        end_dt = datetime.strptime(next_month_str, "%Y-%m-%d") - timedelta(days=1)
        end_str = end_dt.strftime("%Y-%m-%d")
        period_line = (
            f"오늘 날짜(UTC): {today_utc}. 과거 월 백필 대상 기간: {start_str} ~ {end_str} "
            "(역사적 백필 모드이므로 오늘 날짜가 아닌 해당 월 기간의 후보를 모두 정상 평가하십시오.).\n"
        )
    else:
        cutoff_date = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime(
            "%Y-%m-%d"
        )
        period_line = f"오늘 날짜(UTC): {today_utc}. 탐색 대상 기간: {cutoff_date} ~ {today_utc}.\n"
    candidates_json = json.dumps(
        [dict(cand, candidate_index=idx) for idx, cand in enumerate(candidates)],
        ensure_ascii=False,
        indent=2,
    )
    return (
        period_line
        + f"대상 국가 범위: {country_scope}.\n\n"
        "2026년 공식 기관·정책금리 기준 명칭:\n"
        "- 미국(US): Fed(FOMC), BLS, BEA, FRED, 인구조사국\n"
        "- 한국(KR): 한국은행 ECOS, 국가데이터처 KOSIS(구 통계청), 산업통상부(구 산업통상자원부), 재정경제부·기획예산처(구 기획재정부), 관세청\n"
        "- 일본(JP): 일본은행(BOJ), 총무성, 내각부, 경제산업성(METI), 재무성\n"
        "- 중국(CN): 국가통계국(NBS), 인민은행(PBOC — 익일물 역레포 금리 및 LPR), 해관총서(GACC), RatingDog China PMI(구 차이신 PMI)\n"
        "- 유럽(EU): 유럽중앙은행(ECB), 유럽통계청(Eurostat)\n\n"
        "문체·어조 강제 통일 규칙 (어느 모델로 실행되든 반드시 준수):\n"
        "- 기업·기관명은 반드시 공식 사명 표기(NVIDIA, Arm, OpenAI, DeepSeek, TSMC, ASML, 삼성전자, SK하이닉스, 현대자동차그룹 등)를 따르십시오.\n"
        "- summary와 takeaway의 모든 문장은 예외 없이 정중한 격식체('~습니다.', '~입니다.')로만 종결하십시오.\n"
        "- 평서체('~다.', '~했다.', '~된다.', '~있다.'), 개조식('~함', '~임'), 해요체('~요.'), 감정적 과장 수식어는 절대 사용하지 마십시오.\n"
        "- 단정적·과장된 평가 금지: 단일 지표나 초기 속보치만으로 '경기 침체가 확정되었다', '금리 인하가 확실하다' 같은 단정 표현을 쓰지 말고, 발표 수치·시장 예상 대비 차이·정책 경로에 대한 객관적 사실만 서술하십시오.\n"
        "- 사실·수치·정책 영향 중심의 건조하고 객관적인 리서치 에디터 어조를 일관되게 유지하십시오.\n\n"
        "카드 압축 작성 및 출판 원칙 (Google Search 그라운딩 미사용):\n"
        "1. 아래 1차 선별을 통과한 후보 자료에 실제로 근거가 있는 KR/US/EU/JP/CN 공식 거시지표·통화정책·물가·고용·금리·무역 발표만 선별하고, 반드시 해당 후보의 정수 `candidate_index`를 그대로 반환하십시오(공식+뉴스 통합 시 뉴스 근거의 정수 `forecast_candidate_index`도 함께 반환). 후보에 없는 수치나 URL을 지어내지 마십시오.\n"
        "2. 개별 기업 실적, 영업이익, 매출, 주가 리포트 및 찌라시·미확인 루머·가십성 기사는 절대 포함하지 마십시오. tier3_media 미만 출처는 절대 포함하지 마십시오.\n"
        "3. source_type, 공식+뉴스 통합 병합 및 원문 제목 병기 원칙: 공식 발표 후보와 신뢰 뉴스 후보가 동일한 지표나 발표(XXX)를 함께 다루는 경우, 절대 2장으로 중복 작성하지 말고 1장의 통합 카드로 병합하십시오. 이때 source_type='공식+뉴스'로 지정하고 공식 확정치(실제·이전)와 뉴스 예상치·배경을 교차 검증해 작성하며, 공식 기관은 source_name/source_url에, 교차 확인한 뉴스 기사는 forecast_source_name/forecast_source_url에 동시에 묶어 기록하십시오. 공식 발표만 있으면 source_type='공식'(title 한국어, original_title=\"\"), 뉴스만 있으면 source_type='뉴스'로 기록하십시오. tier2_wire 및 tier3_media의 외국어 뉴스 기사는('뉴스'·'공식+뉴스' 모두) 반드시 original_title에 원문 제목을 그대로 병기하되, ' - Reuters', ' - Bloomberg.com' 같은 언론사 접미사는 절대 포함하지 마십시오(한국어 원문 기사는 original_title=\"\").\n"
        "4. 카드 압축 및 부문 태그 원칙: indicator_badge에는 반드시 ['물가', '고용', '금리', '성장', '소비', '무역', '부동산', '심리'] 중 가장 알맞은 순수 한국어 부문명 1개만 입력하십시오. summary는 모든 문장을 '~습니다/~입니다' 체로 작성하되, source_type='뉴스' 및 '공식+뉴스'는 PC 기준 최소 3줄~최대 5줄(180~450자, 최소 3문장)로 구체적 지표명·발표 기관·핵심 수치·배경을 빠뜨리지 않고 서술하고, source_type='공식'은 억지로 분량을 늘리지 말고 핵심 발표 사실만 간결히 정리하십시오. takeaway에는 '시사점:' 접두사 없이 과장·단정 표현을 배제한 1줄 경제 시사점('~습니다/~입니다' 체)을 작성하십시오.\n"
        "5. 예상치(Consensus) 및 figures 조건부 작성 규칙: 전월·전년 대비 % 증감이나 금액·건수·지수·금리 등 실제 숫자로 된 정량 수치 발표일 때만 figures를 '실제 X · 예상 Y · 이전 Z' 순서로 작성하십시오(연설, 의사록, 인터뷰, 일반 정책 발언처럼 정량 지표 수치가 없는 발표는 반드시 figures=\"\"로 비워 두십시오). 후보 내 신뢰 언론 기사에 시장 예상치나 이전치가 명확히 확인되면 반드시 채우고 forecast_source_name과 forecast_source_url을 기록하십시오. 미확인 항목은 '—'로 표기하십시오.\n"
        "6. impact 판정: 성장 호조·물가 둔화·완화적 여건 등 경제/시장에 긍정적이면 'positive', 인플레이션 쇼크·경기 위축·고용 급랭·긴축 충격 등 부정적이면 'negative', 예상 부합·혼조·단순 구조 지표는 'neutral'로 분류하십시오.\n"
        "7. release_id는 '[COUNTRY]-[AGENCY]-[INDICATOR]-[YYYY-MM]' 또는 '-[DD]' 영문 대문자/숫자/하이픈 형식으로 고정하고, 배치 내 유효한 모든 발표를 빠짐없이 포함하십시오.\n"
        "8. 해당 기준에 맞는 신규 발표가 없으면 items를 []로 반환하십시오.\n\n"
        f"1차 선별 통과 후보 목록:\n{candidates_json}\n\n"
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


def is_daily_quota_error(exc: Exception) -> bool:
    """Detect daily RPD quota exhaustion so we switch fallback model immediately."""
    msg = str(exc).lower()
    return any(m in msg for m in ("perday", "per day", "per_day", "requestsperday", "daily", "rpd"))


def is_model_unavailable_error(exc: Exception) -> bool:
    """Detect 404 / unsupported model errors so fallback chain skips gracefully."""
    msg = str(exc).lower()
    return any(
        m in msg
        for m in (
            "404",
            "not found",
            "not_found",
            "unsupported model",
            "invalid model",
            "does not exist",
            "is not supported",
        )
    )


def is_bad_request_error(exc: Exception) -> bool:
    """Detect HTTP 400 / invalid_request client errors so fallback chain and batch-skip can recover."""
    text = f"{type(exc).__name__} {exc}".lower()
    return any(
        m in text
        for m in (
            "400",
            "invalid_request",
            "invalid argument",
            "badrequesterror",
            "createinteractionclienterror",
        )
    )


def _create_genai_client(api_key: str) -> Any:
    """Create google-genai Client with SDK-internal retries disabled to prevent 429 storms."""
    from google import genai  # pylint: disable=import-outside-toplevel

    try:
        return genai.Client(
            api_key=api_key,
            http_options={"retry_options": {"attempts": 1}},
        )
    except Exception:  # noqa: BLE001
        return genai.Client(api_key=api_key)


def _pace_model_call(model_name: str, min_interval: float = MIN_CALL_INTERVAL_SECONDS) -> None:
    """Enforce minimum spacing between consecutive calls to the same model to avoid RPM 429."""
    last_ts = _LAST_MODEL_CALL_AT.get(model_name)
    if last_ts is not None:
        elapsed = time.monotonic() - last_ts
        if elapsed < min_interval:
            wait_sec = min_interval - elapsed
            print(f"[Pace] Waiting {wait_sec:.1f}s before next {model_name} call...", flush=True)
            time.sleep(wait_sec)
    _LAST_MODEL_CALL_AT[model_name] = time.monotonic()


def call_gemini_with_retry_and_fallback(
    client: Any,
    system_instruction: str,
    prompt: str,
    schema: dict[str, Any],
    models: list[str] | None = None,
    max_output_tokens: int = 8192,
    use_google_search: bool = False,
    gemma_min_interval: float | None = None,
) -> tuple[str, str]:
    """Call Gemini across ordered fallback models with RPD circuit-breaking and RPM pacing."""
    model_chain = models if models is not None else resolve_model_chain()
    http_timeout = float(os.getenv("GEMINI_HTTP_TIMEOUT", "45") or "45")
    wall_timeout = int(os.getenv("GEMINI_WALL_TIMEOUT", "75") or "75")
    last_error: Exception | None = None
    saw_quota_error = False

    for model_name in model_chain:
        max_attempts = 3
        rpm_retried = False
        pace_interval = (
            gemma_min_interval
            if (gemma_min_interval is not None and model_name.startswith("gemma"))
            else MIN_CALL_INTERVAL_SECONDS
        )
        for attempt in range(1, max_attempts + 1):
            _pace_model_call(model_name, min_interval=pace_interval)
            print(
                f"[Gemini] Requesting {model_name} (attempt {attempt}/{max_attempts})...",
                flush=True,
            )
            try:
                with _wall_clock_timeout(wall_timeout):
                    gen_config: dict[str, Any] = {
                        "max_output_tokens": max_output_tokens,
                    }
                    if not model_name.startswith("gemma"):
                        gen_config["thinking_level"] = "low"
                    create_kwargs: dict[str, Any] = {
                        "model": model_name,
                        "system_instruction": system_instruction,
                        "input": prompt,
                        "generation_config": gen_config,
                        "response_format": {
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": schema,
                        },
                        "store": False,
                        "timeout": http_timeout,
                    }
                    if use_google_search:
                        create_kwargs["tools"] = [{"type": "google_search"}]
                    interaction = client.interactions.create(**create_kwargs)
                return extract_json_text(interaction), model_name
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                err_snippet = str(exc).replace("\n", " ")[:200]
                if is_model_unavailable_error(exc):
                    print(
                        f"[Fallback] {model_name} unavailable ({err_snippet}); switching model immediately.",
                        flush=True,
                    )
                    break
                if is_rate_limit_error(exc):
                    saw_quota_error = True
                    if is_daily_quota_error(exc):
                        print(
                            f"[CircuitBreaker] {model_name} daily RPD quota exhausted ({err_snippet}); switching model immediately.",
                            flush=True,
                        )
                        break
                    if not rpm_retried and attempt < max_attempts:
                        rpm_retried = True
                        wait_sec = 18.0 + random.uniform(0.0, 2.0)
                        print(
                            f"[RPM-Wait] {model_name} hit 429 RPM limit ({err_snippet}); waiting {wait_sec:.1f}s once...",
                            flush=True,
                        )
                        time.sleep(wait_sec)
                        continue
                    print(
                        f"[Fallback] {model_name} still rate-limited ({err_snippet}); switching to next fallback model.",
                        flush=True,
                    )
                    break
                if is_retryable_api_error(exc):
                    if attempt < max_attempts:
                        wait_sec = (10.0 * attempt) + random.uniform(0.0, 2.0)
                        print(
                            f"[Retry] {model_name} transient error ({type(exc).__name__}: {err_snippet}); waiting {wait_sec:.1f}s...",
                            flush=True,
                        )
                        time.sleep(wait_sec)
                        continue
                    print(
                        f"[Fallback] {model_name} failed after {max_attempts} attempts ({type(exc).__name__}: {err_snippet}); switching to next fallback model.",
                        flush=True,
                    )
                    break
                if is_bad_request_error(exc):
                    print(
                        f"[Fallback] {model_name} rejected request with 400 ({err_snippet}); switching to next fallback model.",
                        flush=True,
                    )
                    break
                raise

    if saw_quota_error:
        raise QuotaExhaustedError(f"All models exhausted quota/rate limits: {last_error}")
    if last_error is not None:
        raise last_error
    return "", ""


def has_trusted_source(source_name: str, source_url: str) -> bool:
    """Verify source_name or URL host comes from a primary agency or trusted media."""
    combined = f"{source_name} {urlparse(source_url).netloc}".lower()
    return any(marker in combined for marker in TRUSTED_SOURCE_MARKERS)


def has_valid_actual_figure(figures: str) -> bool:
    """Ensure the '실제' slot contains a concrete numeric released value rather than text/placeholder."""
    match = re.search(r"실제\s*([^·]+)", str(figures or ""))
    if not match:
        return False
    actual_val = match.group(1).strip()
    if actual_val in ("", "-", "—", "–", "미집계", "N/A", "n/a", "없음", "미정"):
        return False
    return bool(re.search(r"\d", actual_val))


def _is_google_news_host(url: str) -> bool:
    host = urlparse(str(url or "").strip()).netloc.lower()
    return host == "news.google.com" or host.endswith(".news.google.com")


def _is_bad_redirect_host(url: str) -> bool:
    host = urlparse(str(url or "").strip()).netloc.lower()
    return any(
        host == bh or host.endswith(f".{bh}")
        for bh in ("news.google.com", "consent.google.com", "accounts.google.com")
    )


def resolve_google_news_url(url: str) -> tuple[str, str]:
    """Decode a Google News RSS URL into the canonical publisher URL.

    Returns (resolved_url, status) where status is 'ok', 'broken', or 'fallback'.
    """
    cleaned = str(url or "").strip()
    if not _is_google_news_host(cleaned):
        return cleaned, "ok"
    if re.search(r"[\s\x00-\x1f\x7f]", cleaned):
        return "", "broken"
    browser_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }
    try:
        resp = requests.get(cleaned, headers=browser_headers, timeout=10, allow_redirects=True)
        if resp.status_code in (400, 404, 410):
            return "", "broken"
        if resp.status_code == 429 or resp.status_code >= 500 or not resp.ok:
            return cleaned, "fallback"
        final_host = urlparse(resp.url).netloc.lower()
        if any(
            final_host == bh or final_host.endswith(f".{bh}")
            for bh in ("consent.google.com", "accounts.google.com")
        ):
            return cleaned, "fallback"
        html_text = resp.text
        m_sig = re.search(r'data-n-a-sg="([^"]+)"', html_text)
        m_ts = re.search(r'data-n-a-ts="([^"]+)"', html_text)
        m_id = re.search(r'data-n-a-id="([^"]+)"', html_text)
        if not (m_sig and m_ts and m_id):
            return cleaned, "fallback"
        payload = [
            [
                [
                    "Fbv4je",
                    json.dumps(
                        [
                            "garturlreq",
                            [
                                ["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
                                "X",
                                "X",
                                1,
                                [1, 1, 1],
                                1,
                                1,
                                None,
                                0,
                                0,
                                None,
                                0,
                            ],
                            m_id.group(1),
                            int(m_ts.group(1)),
                            m_sig.group(1),
                        ]
                    ),
                    None,
                    "generic",
                ]
            ]
        ]
        batch_resp = requests.post(
            "https://news.google.com/_/DotsSplashUi/data/batchexecute",
            data={"f.req": json.dumps(payload)},
            headers={
                "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
                "User-Agent": browser_headers["User-Agent"],
            },
            timeout=10,
        )
        if batch_resp.status_code == 429 or batch_resp.status_code >= 500 or not batch_resp.ok:
            return cleaned, "fallback"
        for line in batch_resp.text.splitlines():
            s = line.strip()
            if s.startswith("[") and "garturlres" in s:
                outer = json.loads(s)
                inner = json.loads(outer[0][2])
                if isinstance(inner, list) and len(inner) >= 2 and isinstance(inner[1], str):
                    candidate = inner[1].strip()
                    if (
                        candidate.startswith(("https://", "http://"))
                        and not re.search(r"[\s\x00-\x1f\x7f]", candidate)
                        and not _is_bad_redirect_host(candidate)
                    ):
                        return candidate, "ok"
        if '["wrb.fr","Fbv4je",null,null,null,[5]' in batch_resp.text:
            return "", "broken"
        return cleaned, "fallback"
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return cleaned, "fallback"


def resolve_macro_candidates(candidates: list[dict[str, str]]) -> list[dict[str, str]]:
    """Resolve Google News RSS URLs in Stage 1-selected macro candidates while preserving rss_url."""
    resolved_list: list[dict[str, str]] = []
    for cand in candidates:
        item = dict(cand)
        rss_url = str(cand.get("rss_url") or cand.get("url") or "").strip()
        if not rss_url:
            continue
        item["rss_url"] = rss_url
        resolved_url, status = resolve_google_news_url(str(cand.get("url", "")).strip())
        if status == "broken":
            print(f"[SKIP broken Google News URL] {rss_url}", flush=True)
            continue
        if resolved_url != rss_url and _is_google_news_host(rss_url):
            print(f"[ResolveGNews] {rss_url[:60]} -> {resolved_url[:80]}", flush=True)
        item["url"] = resolved_url
        resolved_list.append(item)
    return resolved_list


def bind_grounded_source_url(raw_item: Any, chunk: list[dict[str, str]]) -> bool:
    """Deterministically bind source_url from the input candidate chunk before Pydantic validation."""
    if not isinstance(raw_item, dict):
        return False
    chunk_urls = {str(c.get("url", "")).strip() for c in chunk if str(c.get("url", "")).strip()}
    chunk_rss_to_url = {
        str(c.get("rss_url", "")).strip(): str(c.get("url", "")).strip()
        for c in chunk
        if str(c.get("rss_url", "")).strip() and str(c.get("url", "")).strip()
    }
    cand_idx = raw_item.get("candidate_index")
    if isinstance(cand_idx, int) and not isinstance(cand_idx, bool) and 0 <= cand_idx < len(chunk):
        bound_url = str(chunk[cand_idx].get("url", "")).strip()
        if bound_url:
            raw_item["source_url"] = bound_url
            return True
    raw_url = str(raw_item.get("source_url", "")).strip()
    if raw_url in chunk_urls:
        return True
    if raw_url in chunk_rss_to_url:
        raw_item["source_url"] = chunk_rss_to_url[raw_url]
        return True
    print(f"[SKIP ungrounded source_url] {raw_url}", flush=True)
    return False


def bind_grounded_forecast_url(
    raw_item: Any,
    pool: list[dict[str, str]],
    clear_on_fail: bool = True,
) -> bool:
    """Deterministically bind forecast_source_url from candidate pool before Pydantic validation."""
    if not isinstance(raw_item, dict):
        return False
    pool_urls = {str(c.get("url", "")).strip() for c in pool if str(c.get("url", "")).strip()}
    pool_rss_to_url = {
        str(c.get("rss_url", "")).strip(): str(c.get("url", "")).strip()
        for c in pool
        if str(c.get("rss_url", "")).strip() and str(c.get("url", "")).strip()
    }
    fc_idx = raw_item.get("forecast_candidate_index")
    if isinstance(fc_idx, int) and not isinstance(fc_idx, bool) and 0 <= fc_idx < len(pool):
        bound_url = str(pool[fc_idx].get("url", "")).strip()
        if bound_url:
            raw_item["forecast_source_url"] = bound_url
            return True
    raw_fc_url = str(raw_item.get("forecast_source_url", "")).strip()
    if not raw_fc_url:
        return True
    if raw_fc_url in pool_urls:
        return True
    if raw_fc_url in pool_rss_to_url:
        raw_item["forecast_source_url"] = pool_rss_to_url[raw_fc_url]
        return True
    if clear_on_fail:
        print(f"[CLEAR ungrounded forecast_source_url] {raw_fc_url}", flush=True)
        raw_item["forecast_source_url"] = ""
        raw_item["forecast_source_name"] = ""
        return True
    print(f"[SKIP ungrounded forecast_source_url] {raw_fc_url}", flush=True)
    return False


def verify_live_source_url(url: str) -> bool:
    """Verify source_url is not malformed, 400/404/410, or a generic index/changelog redirect."""
    cleaned = str(url or "").strip()
    if not cleaned.startswith(("https://", "http://")) or re.search(r"[\s\x00-\x1f\x7f]", cleaned):
        return False
    browser_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }
    try:
        resp = requests.get(
            cleaned,
            headers=browser_headers,
            timeout=6,
            allow_redirects=True,
            stream=True,
        )
        if resp.status_code in (400, 404, 410):
            return False
        final_path = urlparse(resp.url).path.rstrip("/").lower()
        if final_path in ("", "/changelog", "/news", "/blog", "/articles", "/press"):
            return False
        return True
    except requests.RequestException:
        return True


def is_clean_macro_item(item: MacroBriefItem) -> bool:
    """Apply inclusion, single-trusted-source, actual-figure, anti-preview, and anti-slop checks."""
    if not item.is_macro_indicator:
        return False
    if not has_trusted_source(item.source_name, item.source_url):
        return False
    if item.source_type in ("공식", "공식+뉴스") and item.figures.strip() and not has_valid_actual_figure(item.figures):
        return False
    if looks_like_preview_headline(item.title) and not has_valid_actual_figure(item.figures):
        return False
    joined_text = " ".join([item.title, item.figures, item.summary, item.takeaway])
    lowered_text = joined_text.lower()
    if any(term in joined_text or term in lowered_text for term in BANNED_CORPORATE_TERMS + BANNED_RUMOR_TERMS):
        return False
    if any(phrase in joined_text for phrase in BANNED_SLOP_PHRASES):
        return False
    if not verify_live_source_url(item.source_url):
        print(f"[SKIP dead/generic URL] {item.source_url}", flush=True)
        return False
    return True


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


def triage_macro_rss_candidates(
    client: Any,
    rss_candidates: list[dict[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]], str, bool]:
    """Stage 1: Filter RSS candidates by >= tier3_media and triage via Gemini 3.5 Flash Lite."""
    eligible_rss: list[dict[str, str]] = []
    for cand in rss_candidates:
        tier = classify_macro_source_tier(cand)
        if tier is None:
            continue
        tagged = dict(cand)
        tagged["source_tier"] = tier
        eligible_rss.append(tagged)

    if not eligible_rss:
        return [], [], "none", False

    triage_model = resolve_triage_model()
    system_instruction = (
        "당신은 미국·한국·유럽·일본·중국 거시경제 뉴스의 1차 선별(Triage)만 수행하는 엄격한 분류기입니다. "
        "기사를 요약하거나 문장을 작성하지 말고, 규칙에 따라 카드화할 가치가 있는 거시경제 뉴스 후보의 idx 정수 목록만 JSON으로 반환하십시오."
    )
    schema = strip_schema_constraints(TriageSelectionResponse.model_json_schema())
    schema["additionalProperties"] = False
    selected: list[dict[str, str]] = []
    triaged_ok: list[dict[str, str]] = []
    quota_exhausted = False

    total_chunks = (len(eligible_rss) + TRIAGE_CHUNK_SIZE - 1) // TRIAGE_CHUNK_SIZE
    for chunk_idx in range(total_chunks):
        chunk = eligible_rss[chunk_idx * TRIAGE_CHUNK_SIZE : (chunk_idx + 1) * TRIAGE_CHUNK_SIZE]
        print(
            f"[Triage] Stage 1 RSS chunk {chunk_idx + 1}/{total_chunks} ({len(chunk)} candidates -> {triage_model})",
            flush=True,
        )
        try:
            raw_json, used_model = call_gemini_with_retry_and_fallback(
                client=client,
                system_instruction=system_instruction,
                prompt=build_triage_prompt(chunk),
                schema=schema,
                models=[triage_model],
                max_output_tokens=1024,
            )
            triage_model = used_model or triage_model
        except QuotaExhaustedError as exc:
            print(f"[Triage] Stage 1 quota exhausted ({exc}); halting triage cleanly.", flush=True)
            quota_exhausted = True
            break
        except Exception as exc:  # noqa: BLE001
            if is_retryable_api_error(exc):
                print(
                    f"[Triage] Stage 1 chunk {chunk_idx + 1}/{total_chunks} failed ({type(exc).__name__}); "
                    "leaving chunk unrecorded for retry.",
                    flush=True,
                )
                continue
            raise

        triaged_ok.extend(chunk)
        if not raw_json:
            continue
        try:
            parsed = TriageSelectionResponse.model_validate_json(raw_json)
        except ValidationError as exc:
            print(f"[Triage] Invalid JSON schema response ({exc}); treating chunk as 0 selected.", flush=True)
            continue

        seen_idx: set[int] = set()
        for idx in sorted(parsed.selected_indices):
            if 0 <= idx < len(chunk) and idx not in seen_idx:
                seen_idx.add(idx)
                selected.append(chunk[idx])

    print(
        f"[Triage] Completed RSS triage: triaged={len(triaged_ok)}/{len(eligible_rss)}, selected={len(selected)}",
        flush=True,
    )
    return selected, triaged_ok, triage_model, quota_exhausted


def request_gemini_macro_items(
    client: Any,
    target_country: str,
    selected_candidates: list[dict[str, str]],
    lookback_days: int,
    backfill_mode: bool = False,
    target_month: str = "",
    start_date: str = "",
    end_date: str = "",
) -> tuple[list[MacroBriefItem], str, bool, set[str], set[str], int]:
    """Stage 2: Call Gemini fallback chain in unified multi-country mega-batches."""
    system_instruction = (
        "당신은 미국·한국·일본·중국·유럽 거시경제 공식 통계와 통화정책을 압축 요약하는 중립적 리서치 에디터입니다. "
        "어느 모델로 실행되든 summary와 takeaway의 모든 문장은 예외 없이 정중한 격식체('~습니다.', '~입니다.')로만 작성하고, "
        "평서체('~다.', '~했다.', '~된다.')나 개조식('~함', '~임')은 절대 사용하지 마십시오. "
        "개별 기업 실적이나 근거 없는 루머·가격 전망은 절대 생성하지 마십시오."
    )
    schema = strip_schema_constraints(MacroBatchResponse.model_json_schema())
    validated_items: list[MacroBriefItem] = []
    used_model = "none"
    quota_exhausted = False
    succeeded_keys: set[str] = set()
    failed_keys: set[str] = set()
    failed_batches = 0
    consecutive_failures = 0

    is_range_bf = bool(backfill_mode or target_month or (start_date and end_date))
    is_gemma_backfill = bool(is_range_bf and resolve_model_chain()[0].startswith("gemma"))
    batch_size = DRAFT_GEMMA_BATCH_SIZE if is_gemma_backfill else DRAFT_MEGA_BATCH_SIZE
    gemma_interval = GEMMA_BACKFILL_CALL_INTERVAL_SECONDS if is_gemma_backfill else None

    daily_context = fetch_daily_market_context(target_country)
    total_chunks = (len(selected_candidates) + batch_size - 1) // batch_size
    run_start = time.monotonic()
    budget_sec = 2100 if is_gemma_backfill else (1320 if is_range_bf else MAX_RUN_SECONDS)

    for chunk_idx in range(total_chunks):
        chunk = selected_candidates[
            chunk_idx * batch_size : (chunk_idx + 1) * batch_size
        ]
        chunk_keys = {str(c.get("source_key", "")).strip() for c in chunk if str(c.get("source_key", "")).strip()}
        if time.monotonic() - run_start > budget_sec:
            print(
                f"[TimeGuard] Budget {budget_sec}s exceeded at batch {chunk_idx + 1}/{total_chunks}; keeping remaining keys unseen.",
                flush=True,
            )
            for rem_cand in selected_candidates[chunk_idx * batch_size :]:
                k = str(rem_cand.get("source_key", "")).strip()
                if k:
                    failed_keys.add(k)
            break
        if is_gemma_backfill:
            chunk = [dict(c, summary=str(c.get("summary", ""))[:800]) for c in chunk]
        print(
            f"[Draft] Stage 2 batch {chunk_idx + 1}/{total_chunks} ({len(chunk)} candidates, gemma_safe={is_gemma_backfill})",
            flush=True,
        )
        try:
            raw_json, used_model = call_gemini_with_retry_and_fallback(
                client=client,
                system_instruction=system_instruction,
                prompt=build_prompt(
                    target_country,
                    lookback_days,
                    chunk,
                    daily_context,
                    target_month=target_month,
                    start_date=start_date,
                    end_date=end_date,
                ),
                schema=schema,
                max_output_tokens=8192,
                gemma_min_interval=gemma_interval,
            )
        except Exception as exc:  # noqa: BLE001
            if not (isinstance(exc, QuotaExhaustedError) or is_retryable_api_error(exc) or is_bad_request_error(exc)):
                raise
            failed_batches += 1
            consecutive_failures += 1
            failed_keys.update(chunk_keys)
            print(
                f"[BatchSkip] Stage 2 batch {chunk_idx + 1}/{total_chunks} failed "
                f"(consecutive={consecutive_failures}/3, {type(exc).__name__}): {str(exc)[:180]}",
                flush=True,
            )
            if consecutive_failures >= 3:
                quota_exhausted = True
                for rem_cand in selected_candidates[(chunk_idx + 1) * batch_size :]:
                    k = str(rem_cand.get("source_key", "")).strip()
                    if k:
                        failed_keys.add(k)
                print("[CircuitBreaker] 3 consecutive batch failures; stopping early to preserve remaining keys.", flush=True)
                break
            continue
        succeeded_keys.update(chunk_keys)
        consecutive_failures = 0
        if not raw_json:
            continue
        payload = json.loads(raw_json)
        raw_items = payload.get("items", []) if isinstance(payload, dict) else []
        if not isinstance(raw_items, list):
            continue
        for raw_item in raw_items:
            if not bind_grounded_source_url(raw_item, chunk):
                continue
            bind_grounded_forecast_url(raw_item, chunk, clear_on_fail=True)
            try:
                validated_items.append(MacroBriefItem.model_validate(raw_item))
            except ValidationError as exc:
                print(f"[SKIP invalid schema item] {exc}", flush=True)
    return validated_items, used_model, quota_exhausted, succeeded_keys, failed_keys, failed_batches


CONSENSUS_EXCLUDED_MARKERS: tuple[str, ...] = (
    "총자산",
    "모기지 금리",
    "gdpnow",
    "임금 추적",
    "스프레드",
    "국채 금리",
    "장단기",
)

CONSENSUS_ELIGIBLE_MARKERS: tuple[str, ...] = (
    "cpi",
    "ppi",
    "pce",
    "소비자물가",
    "생산자물가",
    "인플레이션",
    "고용",
    "실업률",
    "실업수당",
    "jolts",
    "구인건수",
    "소매판매",
    "주택착공",
    "기준금리",
    "정책금리",
    "연방기금금리",
    "소비자심리",
    "pmi",
    "gdp",
    "산업생산",
    "무역수지",
    "수출",
    "경상수지",
)


def is_consensus_eligible_macro_item(entry: dict[str, Any]) -> bool:
    """Return True if a macro release typically has a published Wall Street / market consensus forecast."""
    title_blob = f"{entry.get('title', '')} {entry.get('original_title', '')}".lower()
    if any(excl in title_blob for excl in CONSENSUS_EXCLUDED_MARKERS):
        return False
    return any(elig in title_blob for elig in CONSENSUS_ELIGIBLE_MARKERS)


def _find_pending_forecast_items(
    index_items: list[dict[str, Any]],
    lookback_days: int = 14,
    limit: int = 10,
) -> list[dict[str, str]]:
    """Return up to `limit` recent quantitative consensus-eligible cards missing forecast and/or previous."""
    cutoff_date = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    pending: list[dict[str, str]] = []
    for entry in index_items:
        figures = str(entry.get("figures", ""))
        if not has_valid_actual_figure(figures):
            continue
        needs_forecast = "예상 —" in figures or "예상 미집계" in figures
        needs_prev = "이전 —" in figures
        if not (needs_forecast or needs_prev):
            continue
        if str(entry.get("date", "")) < cutoff_date:
            continue
        if not is_consensus_eligible_macro_item(entry):
            continue
        pending.append(
            {
                "id": str(entry.get("id", "")),
                "country": str(entry.get("country", "")),
                "title": str(entry.get("title", "")),
                "date": str(entry.get("date", "")),
                "figures": figures,
            }
        )
        if len(pending) >= limit:
            break
    return pending


def _build_consensus_search_query(item: dict[str, str]) -> tuple[str, str]:
    """Build a natural-language Google News RSS query (query, locale) without rigid YYYY-MM strings."""
    title = str(item.get("title", ""))
    country = str(item.get("country", "US"))
    lowered = title.lower()

    if "실업수당" in title:
        return '"initial jobless claims" (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "jolts" in lowered or "구인건수" in title:
        return '"JOLTS" "job openings" (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "생산자물가" in title or "ppi" in lowered:
        if country == "KR":
            return "한국 생산자물가 (전월 대비 OR 전월비 OR 예상)", "hl=ko&gl=KR&ceid=KR:ko"
        return 'US (PPI OR "producer price index") (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "소비자물가" in title or "cpi" in lowered:
        if country == "KR":
            return "한국 소비자물가 (예상 OR 전망 OR 전월)", "hl=ko&gl=KR&ceid=KR:ko"
        return f"{country} CPI inflation (expected OR forecast OR consensus)", "hl=en-US&gl=US&ceid=US:en"
    if "개인소득" in title:
        return 'US "personal income" (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "광의 실업률" in title or "u-6" in lowered or "실업률" in title:
        return 'US "unemployment rate" (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "주택착공" in title:
        return 'US "housing starts" (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "소매판매" in title:
        return 'US "retail sales" (expected OR forecast OR consensus)', "hl=en-US&gl=US&ceid=US:en"
    if "소비자심리" in title or "미시간" in title:
        return '"University of Michigan" "consumer sentiment" (expected OR forecast)', "hl=en-US&gl=US&ceid=US:en"
    if "연방기금금리" in title:
        return '"Federal Reserve" interest rate (expected OR forecast OR decision)', "hl=en-US&gl=US&ceid=US:en"
    if "한국은행" in title and "기준금리" in title:
        return "한국은행 기준금리 (시장 예상 OR 동결 OR 인하)", "hl=ko&gl=KR&ceid=KR:ko"
    if "일본은행" in title or country == "JP":
        return '"Bank of Japan" (rate OR inflation) (expected OR forecast)', "hl=en-US&gl=US&ceid=US:en"
    return f"{title} (expected OR forecast OR consensus)", "hl=en-US&gl=US&ceid=US:en"


def _extract_consensus_excerpt(article_url: str, fallback_snippet: str) -> str:
    """Fetch public article text and extract sentences mentioning forecast/consensus/previous figures."""
    import html as html_lib

    host = urlparse(article_url).netloc.lower()
    if not article_url or host == "news.google.com" or host.endswith(".news.google.com"):
        return fallback_snippet
    try:
        resp = requests.get(article_url, headers=HTTP_HEADERS, timeout=6)
        if not resp.ok or "text/html" not in resp.headers.get("Content-Type", "").lower():
            return fallback_snippet
        body = re.sub(r"(?is)<(script|style|noscript|header|footer|nav).*?</\1>", " ", resp.text)
        text = html_lib.unescape(re.sub(r"<[^>]+>", " ", body))
        text = re.sub(r"\s+", " ", text).strip()
        keywords = (
            "forecast",
            "expected",
            "consensus",
            "estimate",
            "polled",
            "economists",
            "previously",
            "prior",
            "예상",
            "전망",
            "컨센서스",
            "이전",
            "전월",
        )
        snippets: list[str] = []
        lowered = text.lower()
        for kw in keywords:
            idx = lowered.find(kw)
            if idx != -1:
                start = max(0, idx - 180)
                end = min(len(text), idx + 260)
                snippets.append(text[start:end].strip())
                if sum(len(s) for s in snippets) >= 1000:
                    break
        if snippets:
            return " ... ".join(snippets)[:1200]
        return (fallback_snippet or text[:500])[:600]
    except requests.RequestException:
        return fallback_snippet


def fetch_consensus_evidence_for_pending(
    pending_items: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Collect free targeted news evidence via Google News RSS (when:14d) for pending forecast/previous slots."""
    import urllib.parse

    trusted_hosts = (
        "reuters.com",
        "cnbc.com",
        "marketwatch.com",
        "bloomberg.com",
        "wsj.com",
        "ft.com",
        "nikkei.com",
        "yna.co.kr",
        "finance.yahoo.com",
        "tradingeconomics.com",
        "investing.com",
        "apnews.com",
    )
    evidence: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for item in pending_items:
        query, locale_params = _build_consensus_search_query(item)
        rss_url = (
            f"https://news.google.com/rss/search?q={urllib.parse.quote(query + ' when:14d')}"
            f"&{locale_params}"
        )
        added_for_item = 0
        try:
            resp = requests.get(rss_url, headers=HTTP_HEADERS, timeout=8)
            if not resp.ok:
                continue
            root = ET.fromstring(resp.text)
            for title, link, raw_date, desc, src_pub, src_url in _extract_feed_entries(root):
                if not link or link in seen_urls:
                    continue
                pub_host = urlparse(src_url).netloc.lower() if src_url else ""
                if not pub_host or not any(
                    pub_host == dom or pub_host.endswith(f".{dom}") for dom in trusted_hosts
                ):
                    continue
                rss_link = str(link).strip()
                resolved_link, link_status = resolve_google_news_url(rss_link)
                if link_status == "broken":
                    continue
                seen_urls.add(rss_link)
                seen_urls.add(resolved_link)
                clean_desc = re.sub(r"<[^>]+>", " ", desc)[:360].strip()
                pub_name = normalize_publisher_name(src_pub or pub_host, src_url or resolved_link)
                evidence.append(
                    {
                        "target_release_id": item["id"],
                        "source_name": pub_name,
                        "url": resolved_link,
                        "rss_url": rss_link,
                        "title": title,
                        "excerpt": clean_desc or title,
                    }
                )
                added_for_item += 1
                if added_for_item >= 2:
                    break
        except (requests.RequestException, ET.ParseError):
            continue
    return evidence


def _count_missing_figure_slots(figures: str) -> int:
    """Count how many of forecast ('예상') / previous ('이전') slots are still missing."""
    text = str(figures or "")
    missing = 0
    if "예상 —" in text or "예상 미집계" in text:
        missing += 1
    if "이전 —" in text:
        missing += 1
    return missing


def backfill_missing_forecasts(
    client: Any,
    index_items: list[dict[str, Any]],
    candidates: list[dict[str, str]],
) -> int:
    """Backfill missing market consensus forecast and/or previous figures from trusted news evidence."""
    pending_items = _find_pending_forecast_items(index_items, lookback_days=14, limit=10)
    if not pending_items:
        return 0

    news_candidates = [
        {
            "source_name": normalize_publisher_name(
                str(cand.get("agency", "")),
                str(cand.get("publisher_url", "") or cand.get("url", "")),
            ),
            "url": str(cand.get("url", "")),
            "title": str(cand.get("title", "")),
            "excerpt": _extract_consensus_excerpt(
                str(cand.get("url", "")),
                str(cand.get("summary", ""))[:400],
            ),
        }
        for cand in candidates
        if str(cand.get("source_key", "")).startswith("RSS:")
        and any(
            marker in f"{cand.get('agency', '')} {cand.get('url', '')} {cand.get('publisher_url', '')}".lower()
            for marker in ("cnbc", "marketwatch", "nikkei", "연합뉴스", "yna", "reuters", "wsj", "ft", "bloomberg")
        )
    ]
    targeted_evidence = fetch_consensus_evidence_for_pending(pending_items)
    combined_evidence = targeted_evidence + news_candidates[:12]
    if not combined_evidence:
        print(
            f"[ForecastBackfill] No free consensus news evidence found for {len(pending_items)} pending item(s).",
            flush=True,
        )
        return 0

    system_instruction = (
        "당신은 거시경제 지표의 시장 예상치(컨센서스)와 이전 발표치를 검증된 신뢰 언론 기사에서 추출하는 "
        "금융 데이터 에디터입니다. 제공된 기사 근거(title/excerpt)에 해당 발표의 예상치 또는 이전치가 "
        "명확히 숫자로 기재된 경우에만 업데이트를 반환하고, 근거가 부족하면 절대 추측하지 말고 생략하십시오."
    )
    prompt = (
        "아래 '예상 —'(또는 '예상 미집계') 또는 '이전 —'이 비어 있는 핵심 거시경제 지표 목록에 대해, "
        "함께 제공된 신뢰 언론 기사 근거 목록에서 예상치 또는 이전치가 명확히 확인되는 항목만 "
        "updated_figures('실제 X · 예상 Y · 이전 Z')와 해당 근거의 forecast_source_name, forecast_source_url을 반환하십시오.\n"
        "- 제공된 기사 근거 목록에 없는 출처 URL이나 수치는 절대 지어내지 마십시오.\n"
        "- 기존 figures의 '실제' 수치는 한 글자도 바꾸지 말고, 확인된 '예상' 및/또는 '이전' 수치만 교체하십시오.\n"
        "- 예상치나 이전치 중 최소 1개 이상 새로 확인되지 않은 지표는 updates 배열에서 제외하십시오.\n\n"
        f"예상·이전치 보완 대기 목록 (최대 10건):\n{json.dumps(pending_items, ensure_ascii=False, indent=2)}\n\n"
        f"수집된 신뢰 언론 기사 근거 목록:\n{json.dumps([dict(ev, forecast_candidate_index=idx) for idx, ev in enumerate(combined_evidence)], ensure_ascii=False, indent=2)}\n"
    )
    print(
        f"[ForecastBackfill] Free targeted evidence={len(targeted_evidence)} (+rss={len(news_candidates[:12])}) "
        f"for {len(pending_items)} pending core macro indicator(s)...",
        flush=True,
    )
    try:
        raw_json, used_model = call_gemini_with_retry_and_fallback(
            client=client,
            system_instruction=system_instruction,
            prompt=prompt,
            schema=strip_schema_constraints(ForecastUpdateBatch.model_json_schema()),
            max_output_tokens=4096,
            use_google_search=False,
        )
        print(f"[ForecastBackfill] Completed via {used_model}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[ForecastBackfill] Skipped due to API error: {exc}", flush=True)
        return 0
    if not raw_json:
        return 0
    payload = json.loads(raw_json)
    raw_updates = payload.get("updates", []) if isinstance(payload, dict) else []
    if not isinstance(raw_updates, list):
        return 0

    candidate_urls = {str(ev.get("url", "")).strip() for ev in combined_evidence if ev.get("url")}
    entries_by_id: dict[str, dict[str, Any]] = {
        str(entry.get("id", "")): entry for entry in index_items if entry.get("id")
    }
    updated_count = 0
    for raw_upd in raw_updates:
        if not bind_grounded_forecast_url(raw_upd, combined_evidence, clear_on_fail=False):
            continue
        try:
            upd = ForecastUpdateItem.model_validate(raw_upd)
        except ValidationError as exc:
            print(f"[SKIP invalid forecast update] {exc}", flush=True)
            continue
        target_entry = entries_by_id.get(upd.release_id)
        if not target_entry:
            continue
        old_figures = str(target_entry.get("figures", ""))
        if _count_missing_figure_slots(upd.updated_figures) >= _count_missing_figure_slots(old_figures):
            continue
        if upd.forecast_source_url not in candidate_urls:
            continue
        clean_fc_source = normalize_publisher_name(upd.forecast_source_name, upd.forecast_source_url)
        target_entry["figures"] = upd.updated_figures
        target_entry["forecast_source_name"] = clean_fc_source
        target_entry["forecast_source_url"] = upd.forecast_source_url
        if target_entry.get("source_type") == "공식":
            target_entry["source_type"] = "공식+뉴스"
        updated_count += 1
        print(
            f"[BACKFILL forecast] {upd.release_id} <- {clean_fc_source} ({upd.updated_figures})",
            flush=True,
        )
    return updated_count


def fixture_macro_items() -> list[MacroBriefItem]:
    """Provide deterministic fixture data for offline --dry-run-fixture tests."""
    return [
        MacroBriefItem(
            release_id="US-BLS-CPI-2026-12",
            country="US",
            indicator_badge="물가",
            title="미국 2026년 12월 소비자물가지수(CPI) 발표 요약",
            published_date="2026-12-17",
            impact="positive",
            figures="실제 2.7% · 예상 2.7% · 이전 2.6%",
            summary=(
                "미 노동통계국(BLS) 12월 CPI는 전년비 2.7%로 시장 예상치에 부합했습니다. "
                "주거비 상승 폭이 점진적으로 둔화되면서 근원 물가의 하향 안정 흐름이 유지되었습니다."
            ),
            takeaway="물가 경로가 예상 범위 내에 머물면서 연준 통화정책 불확실성이 완화되는 우호적 신호입니다.",
            source_name="미국 노동통계국 (BLS)",
            source_url="https://www.bls.gov/cpi/",
            forecast_source_name="Reuters",
            forecast_source_url="https://www.reuters.com/markets/us/",
            is_macro_indicator=True,
        )
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the macro draft script."""
    parser = argparse.ArgumentParser(description="Generate SentryRadar card-first macro briefings.")
    parser.add_argument(
        "--country",
        choices=["ALL", "KR", "US", "EU", "JP", "CN"],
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
        "--month",
        default="",
        help="Optional target YYYY-MM month for historical backfill.",
    )
    parser.add_argument(
        "--start-date",
        default="",
        help="Optional inclusive backfill start date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--end-date",
        default="",
        help="Optional inclusive backfill end date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--ignore-seen-cache",
        action="store_true",
        help="Ignore seen_sources cache during backfill (still blocks reported items).",
    )
    parser.add_argument(
        "--backfill-mode",
        action="store_true",
        help="Enable extended 22m time budget and non-fatal partial-save retries.",
    )
    parser.add_argument(
        "--dry-run-fixture",
        action="store_true",
        help="Run offline verification with built-in fixture data.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Pre-check feeds, call Gemini only on unseen releases, and update posts_index.json."""
    args = parse_args(argv)
    reported_payload = load_reported()
    reported_map: dict[str, Any] = reported_payload.setdefault("reported", {})
    seen_sources: dict[str, Any] = reported_payload.setdefault("seen_sources", {})

    triage_model = "none"
    draft_model = "none"
    official_candidates: list[dict[str, str]] = []
    triaged_rss: list[dict[str, str]] = []
    selected_rss: list[dict[str, str]] = []
    quota_exhausted = False
    succeeded_keys: set[str] = set()
    failed_keys: set[str] = set()
    failed_batches = 0
    client: Any = None
    target_month = args.month.strip()
    start_date, end_date = _validate_and_normalize_range(
        args.start_date, args.end_date, target_month, datetime.now(timezone.utc).date()
    )
    is_range_bf = bool(args.backfill_mode or target_month or (start_date and end_date))

    if args.dry_run_fixture:
        candidates_to_record: list[dict[str, str]] = []
        macro_items = fixture_macro_items()
    else:
        country_buckets = collect_macro_candidates(
            args.country,
            args.lookback_days,
            seen_sources,
            target_month=target_month,
            start_date=start_date,
            end_date=end_date,
            ignore_seen_cache=bool(args.ignore_seen_cache),
        )
        all_candidates = [
            cand
            for country_code in ("KR", "US", "EU", "JP", "CN")
            for cand in country_buckets.get(country_code, [])
        ]
        if not all_candidates:
            preview_index = load_posts_index()
            preview_items: list[dict[str, Any]] = preview_index.get("items", [])
            has_pending_forecasts = (
                not is_range_bf
                and bool(_find_pending_forecast_items(preview_items, lookback_days=14, limit=1))
            )
            if not has_pending_forecasts:
                print("No new macro candidates detected; skipping Gemini API call.")
                print(
                    "[Summary] triage_model=none draft_model=none official=0 triaged_rss=0 "
                    "selected_rss=0 created=0 seen_added=0 quota_exhausted=false",
                    flush=True,
                )
                return 0
            print(
                "No new macro candidates detected, but pending core consensus forecasts exist; "
                "proceeding to grounded forecast backfill.",
                flush=True,
            )

        official_candidates = [
            dict(cand, source_tier="tier1_official")
            for cand in all_candidates
            if not str(cand.get("source_key", "")).startswith("RSS:")
        ]
        rss_candidates = [
            cand
            for cand in all_candidates
            if str(cand.get("source_key", "")).startswith("RSS:")
        ]

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
        client = _create_genai_client(api_key)

        if rss_candidates:
            selected_rss, triaged_rss, triage_model, triage_quota_hit = (
                triage_macro_rss_candidates(client=client, rss_candidates=rss_candidates)
            )
            quota_exhausted = triage_quota_hit

        selected_rss = resolve_macro_candidates(selected_rss)
        stage2_candidates = official_candidates + selected_rss
        candidates_to_record = official_candidates + triaged_rss
        if stage2_candidates:
            (
                macro_items,
                draft_model,
                draft_quota_hit,
                succeeded_keys,
                failed_keys,
                failed_batches,
            ) = request_gemini_macro_items(
                client=client,
                target_country=args.country,
                selected_candidates=stage2_candidates,
                lookback_days=args.lookback_days,
                backfill_mode=is_range_bf,
                target_month=target_month,
                start_date=start_date,
                end_date=end_date,
            )
            quota_exhausted = quota_exhausted or draft_quota_hit
        else:
            macro_items = []

    url_to_source_key: dict[str, str] = {}
    candidate_source_by_url: dict[str, str] = {}
    for cand in list(candidates_to_record) + list(selected_rss):
        s_key = str(cand.get("source_key", "")).strip()
        agency = str(cand.get("agency", "")).strip()
        for u in (str(cand.get("url", "")).strip(), str(cand.get("rss_url", "")).strip()):
            if not u:
                continue
            if s_key:
                url_to_source_key[u] = s_key
            if agency:
                candidate_source_by_url[u] = agency

    index_payload = load_posts_index()
    index_items: list[dict[str, Any]] = index_payload.setdefault("items", [])
    existing_ids = {str(entry.get("id", "")) for entry in index_items}
    existing_urls = {str(entry.get("source_url", "")) for entry in index_items}

    created_count = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    for item in macro_items:
        item.title = normalize_official_company_names(item.title)
        item.summary = normalize_official_company_names(enforce_formal_korean_style(item.summary))
        item.takeaway = normalize_official_company_names(enforce_formal_korean_style(item.takeaway))
        if item.release_id in reported_map or item.release_id in existing_ids:
            print(f"[SKIP duplicate id] {item.release_id}")
            continue
        if item.source_url in existing_urls:
            print(f"[SKIP duplicate source_url] {item.source_url}")
            continue
        if not is_clean_macro_item(item):
            print(f"[SKIP filtered] {item.release_id} did not pass macro quality guard")
            continue

        reported_map[item.release_id] = {
            "title": item.title,
            "country": item.country,
            "published_date": item.published_date,
            "source_url": item.source_url,
            "recorded_at": now_iso,
        }
        matched_key = url_to_source_key.get(item.source_url) or f"PUBLISHED:{item.source_url}"
        seen_sources[matched_key] = now_iso
        entry_payload: dict[str, Any] = {
            "id": item.release_id,
            "title": item.title,
            "original_title": strip_publisher_suffix(item.original_title, item.source_name, item.source_url),
            "date": item.published_date,
            "country": item.country,
            "source_type": item.source_type,
            "indicator": item.indicator_badge,
            "impact": item.impact,
            "figures": item.figures,
            "summary": item.summary,
            "takeaway": item.takeaway,
            "source_name": normalize_publisher_name(
                candidate_source_by_url.get(item.source_url, item.source_name),
                item.source_url,
            ),
            "source_url": item.source_url,
        }
        if item.forecast_source_name and item.forecast_source_url:
            entry_payload["forecast_source_name"] = item.forecast_source_name
            entry_payload["forecast_source_url"] = item.forecast_source_url
        index_items.insert(0, entry_payload)
        existing_ids.add(item.release_id)
        existing_urls.add(item.source_url)
        created_count += 1
        print(f"[CREATED] {item.release_id} ({item.country} / {item.impact})")

    backfilled_count = 0
    is_backfill_run = is_range_bf
    if (
        not args.dry_run_fixture
        and not is_backfill_run
        and not quota_exhausted
        and client is not None
    ):
        backfilled_count = backfill_missing_forecasts(client, index_items, selected_rss)

    seen_added = 0
    if not args.dry_run_fixture:
        stage2_key_set = {
            str(cand.get("source_key", "")).strip()
            for cand in (official_candidates + selected_rss)
            if cand.get("source_key")
        }
        rejected_keys = {
            str(cand.get("source_key", "")).strip()
            for cand in triaged_rss
            if str(cand.get("source_key", "")).strip() and str(cand.get("source_key", "")).strip() not in stage2_key_set
        }
        keys_to_mark: set[str] = set()
        keys_to_mark.update(succeeded_keys)
        if succeeded_keys or (triaged_rss and not (official_candidates or selected_rss)):
            keys_to_mark.update(rejected_keys)
        keys_to_mark.difference_update(failed_keys)
        for s_key in keys_to_mark:
            if s_key and s_key not in seen_sources:
                seen_sources[s_key] = now_iso
                seen_added += 1

    if created_count > 0 or backfilled_count > 0:
        REPORTED_PATH.write_text(
            json.dumps(reported_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        INDEX_DATA_PATH.write_text(
            json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    elif seen_added > 0:
        REPORTED_PATH.write_text(
            json.dumps(reported_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"Updated seen_sources (+{seen_added}); no new verified macro indicator items created.")
    else:
        print("No new verified macro indicator items created.")

    print(
        f"[Summary] triage_model={triage_model} draft_model={draft_model} "
        f"official={len(official_candidates)} triaged_rss={len(triaged_rss)} "
        f"selected_rss={len(selected_rss)} created={created_count} seen_added={seen_added} "
        f"failed_batches={failed_batches} failed_urls={len(failed_keys)} "
        f"quota_exhausted={'true' if quota_exhausted else 'false'}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
