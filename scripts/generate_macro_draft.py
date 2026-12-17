"""Automated macro indicator draft generator using Gemini API + Google Search."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import requests
from pydantic import BaseModel, Field, field_validator

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT_DIR / "templates" / "macro_post.html"
REPORTED_PATH = ROOT_DIR / "data" / "reported_macro.json"
INDEX_DATA_PATH = ROOT_DIR / "data" / "posts_index.json"
POSTS_DIR = ROOT_DIR / "posts"

BASE_URL = "https://sentryradar.github.io/macro"
GEMINI_MODEL = "gemini-3.8-flash"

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
    "Financial Times",
    "FT",
    "AP",
    "Nikkei",
    "Yonhap",
    "연합뉴스",
    "닛케이",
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
    consensus_outlets: list[str] = Field(..., min_length=2, max_length=6)
    consensus_summary: str = Field(..., min_length=40, max_length=700)
    trend_and_base_effect: str = Field(..., min_length=40, max_length=700)
    market_reaction: MarketReactionFact | None = None
    sources: list[OfficialSourceItem] = Field(..., min_length=1, max_length=5)
    is_macro_indicator: bool = True


class MacroBatchResponse(BaseModel):
    """Top-level JSON container returned by Gemini."""

    items: list[MacroBriefItem] = Field(default_factory=list, max_length=4)


def fetch_optional_official_context(lookback_days: int) -> str:
    """Gather optional verified context from FRED/ECOS APIs and public official RSS."""
    snippets: list[str] = []
    fred_key = os.getenv("FRED_API_KEY", "").strip()
    if fred_key:
        fred_series = {
            "CPIAUCSL": "US CPI All Urban Consumers",
            "CPILFESL": "US Core CPI",
            "UNRATE": "US Unemployment Rate",
            "FEDFUNDS": "Effective Federal Funds Rate",
        }
        for series_id, label in fred_series.items():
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
                    timeout=10,
                )
                if resp.ok:
                    obs = resp.json().get("observations", [])
                    if obs:
                        latest = obs[0]
                        snippets.append(
                            f"[FRED] {label} ({series_id}): {latest.get('value')} "
                            f"(date={latest.get('date')})"
                        )
            except requests.RequestException:
                continue

    ecos_key = os.getenv("ECOS_API_KEY", "").strip()
    if ecos_key:
        end_str = datetime.now(timezone.utc).strftime("%Y%m")
        start_str = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y%m")
        try:
            resp = requests.get(
                f"https://ecos.bok.or.kr/api/StatisticSearch/{ecos_key}/json/kr/1/5/722Y001/M/{start_str}/{end_str}/0101000",
                timeout=10,
            )
            if resp.ok:
                rows = resp.json().get("StatisticSearch", {}).get("row", [])
                if rows:
                    last = rows[-1]
                    snippets.append(
                        f"[BOK ECOS] 한국은행 기준금리: {last.get('DATA_VALUE')}% "
                        f"(TIME={last.get('TIME')})"
                    )
        except requests.RequestException:
            pass

    rss_feeds = [
        ("Fed", "https://www.federalreserve.gov/feeds/press_monetary.xml"),
        ("BLS CPI", "https://www.bls.gov/feed/cpi.rss"),
        ("BLS Employment", "https://www.bls.gov/feed/empsit.rss"),
        ("BOJ", "https://www.boj.or.jp/en/rss/whatsnew.xml"),
    ]
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days + 2)
    for agency_name, url in rss_feeds:
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": "SentryRadarBot/1.0 (+https://sentryradar.github.io/)"},
                timeout=10,
            )
            if not resp.ok:
                continue
            root = ET.fromstring(resp.text)
            titles = [
                el.text.strip()
                for el in root.findall(".//item/title")
                if el.text and el.text.strip()
            ][:3]
            if titles:
                snippets.append(
                    f"[RSS {agency_name} since {cutoff.strftime('%Y-%m-%d')}] "
                    + " | ".join(titles)
                )
        except (requests.RequestException, ET.ParseError):
            continue

    return "\n".join(snippets) if snippets else "없음 (Google Search 그라운딩으로 최신 공식 발표 직접 확인)"


def build_prompt(target_country: str, lookback_days: int, official_context: str) -> str:
    """Build strict deterministic prompt for official US/KR/JP/CN macro indicators."""
    country_scope = (
        "US, KR, JP, CN 전체"
        if target_country == "ALL"
        else f"{target_country} ({COUNTRY_LABELS[target_country]})"
    )
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cutoff_date = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime(
        "%Y-%m-%d"
    )
    return (
        f"오늘 날짜(UTC): {today_utc}. 탐색 대상 기간: {cutoff_date} ~ {today_utc}.\n"
        f"대상 국가 범위: {country_scope}.\n\n"
        "수집 대상 기관과 지표:\n"
        "- 미국(US): Fed(기준금리/FOMC), BLS(CPI/PPI/고용보고서), FRED/BEA(GDP/PCE)\n"
        "- 한국(KR): 한국은행 ECOS(기준금리/금통위), 통계청 KOSIS(소비자물가/고용/산업활동), 무역수지\n"
        "- 일본(JP): 일본은행 BOJ(정책금리/금융정책결정회의), 총무성 통계국(CPI/실업률), 내각부(GDP)\n"
        "- 중국(CN): 국가통계국 NBS(CPI/PPI/GDP/PMI/산업생산), 인민은행 PBOC(LPR/정책금리)\n\n"
        "엄격한 필터링 규칙:\n"
        "1. 개별 기업 실적, 영업이익, 매출, 주가 리포트는 절대 포함하지 마십시오.\n"
        "2. 실제 공식 발표가 확인된 지표만 작성하고, 미확인 수치나 추정치를 지어내지 마십시오.\n"
        "3. market_reaction(환율/금리/증시 당일 반응)은 실제 보도에서 구체적 수치(예: 달러/원 +5.2원, "
        "미 국채 10년물 4.18% 등)가 확인된 항목만 기록하고, 확인된 수치가 없으면 반드시 null로 두십시오.\n"
        "4. consensus_summary는 Reuters, Bloomberg, WSJ, CNBC 등 공신력 있는 매체 2곳 이상이 공통으로 "
        "짚은 해석만 요약하고 consensus_outlets에 실제 확인된 매체명 2개 이상을 적으십시오.\n"
        "5. 근거 없는 미래 예측, 전망, 투자 권유, 과장 표현 없이 차분한 ~합니다/~입니다 체로 작성하십시오.\n"
        "6. release_id는 '[COUNTRY]-[AGENCY]-[INDICATOR]-[YYYY-MM]' 또는 '-[DD]' 영문 대문자/숫자/하이픈으로 고정하십시오.\n"
        "7. 해당 기간 내 검증 가능한 신규 거시지표 공식 발표가 없으면 items를 빈 배열 []로 반환하십시오.\n\n"
        f"사전 조회된 공식 참고 컨텍스트:\n{official_context}\n"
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


def has_verified_number(text: str | None) -> bool:
    """Return True when text contains at least one concrete numeric figure."""
    if not text:
        return False
    return bool(re.search(r"\d", text))


def has_valid_consensus_outlets(outlets: list[str]) -> bool:
    """Verify at least two distinct reputable outlets back the consensus summary."""
    normalized = {
        outlet.strip().lower()
        for outlet in outlets
        if any(allowed.lower() in outlet.lower() for allowed in ALLOWED_OUTLETS)
    }
    return len(normalized) >= 2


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
        return {"reported": {}}
    return json.loads(REPORTED_PATH.read_text(encoding="utf-8"))


def load_posts_index() -> dict[str, Any]:
    """Load structured macro archive metadata JSON."""
    if not INDEX_DATA_PATH.exists():
        return {"items": []}
    return json.loads(INDEX_DATA_PATH.read_text(encoding="utf-8"))


def request_gemini_macro_items(target_country: str, lookback_days: int) -> list[MacroBriefItem]:
    """Call Gemini 3.8 Flash Interactions API with Google Search grounding."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")

    from google import genai  # pylint: disable=import-outside-toplevel

    client = genai.Client(api_key=api_key)
    official_context = fetch_optional_official_context(lookback_days)
    system_instruction = (
        "당신은 미국·한국·일본·중국 거시경제 공식 통계만 다루는 중립적 리서치 에디터입니다. "
        "모든 문장은 사실에 근거한 객관적 ~합니다/~입니다 체로만 작성하고, "
        "개별 기업 실적이나 근거 없는 가격 전망은 절대 생성하지 마십시오."
    )
    interaction = client.interactions.create(
        model=GEMINI_MODEL,
        system_instruction=system_instruction,
        input=build_prompt(target_country, lookback_days, official_context),
        tools=[{"type": "google_search"}],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": MacroBatchResponse.model_json_schema(),
        },
        store=False,
    )
    raw_json = extract_json_text(interaction)
    if not raw_json:
        return []
    parsed = MacroBatchResponse.model_validate_json(raw_json)
    return parsed.items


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
    """Generate new macro HTML drafts and update tracking files."""
    args = parse_args(argv)
    candidates = (
        fixture_macro_items()
        if args.dry_run_fixture
        else request_gemini_macro_items(args.country, args.lookback_days)
    )

    reported_payload = load_reported()
    reported_map: dict[str, Any] = reported_payload.setdefault("reported", {})
    index_payload = load_posts_index()
    index_items: list[dict[str, Any]] = index_payload.setdefault("items", [])
    existing_urls = {str(entry.get("url", "")) for entry in index_items}

    created_count = 0
    POSTS_DIR.mkdir(parents=True, exist_ok=True)

    for item in candidates:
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
            "recorded_at": datetime.now(timezone.utc).isoformat(),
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
