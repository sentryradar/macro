"""Deterministic index.html and sitemap.xml builder for SentryRadar Macro."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

ROOT_DIR = Path(__file__).resolve().parent.parent
INDEX_DATA_PATH = ROOT_DIR / "data" / "posts_index.json"
INDEX_HTML_PATH = ROOT_DIR / "index.html"
SITEMAP_PATH = ROOT_DIR / "sitemap.xml"

BASE_URL = "https://sentryradar.github.io/macro"
AUTO_BLOCK_PATTERN = re.compile(
    r"/\*\s*AUTO-DATA-START\s*\*/.*?/\*\s*AUTO-DATA-END\s*\*/",
    re.DOTALL,
)


def load_index_items(path: Path = INDEX_DATA_PATH) -> list[dict[str, Any]]:
    """Load and deterministically sort macro index items newest-first."""
    if not path.exists():
        return []
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    raw_items: list[dict[str, Any]] = payload.get("items", [])

    non_templates = [
        item for item in raw_items if str(item.get("url", "")) != "posts/sample-indicator.html"
    ]
    templates = [
        item for item in raw_items if str(item.get("url", "")) == "posts/sample-indicator.html"
    ]
    non_templates.sort(
        key=lambda item: (str(item.get("date", "")), str(item.get("url", ""))),
        reverse=True,
    )
    return non_templates + templates


def render_indicators_js_block(items: list[dict[str, Any]]) -> str:
    """Render the locked JS data block injected into macro/index.html."""
    serialized = json.dumps(items, ensure_ascii=False, indent=6)
    lines = serialized.splitlines()
    if len(lines) >= 2:
        lines[0] = "    const INDICATORS = ["
        lines[-1] = "    ];"
    formatted = "\n".join(lines)
    return f"/* AUTO-DATA-START */\n{formatted}\n    /* AUTO-DATA-END */"


def update_index_html(
    items: list[dict[str, Any]],
    index_path: Path = INDEX_HTML_PATH,
) -> None:
    """Replace only the AUTO-DATA markers inside macro/index.html."""
    content = index_path.read_text(encoding="utf-8")
    if not AUTO_BLOCK_PATTERN.search(content):
        raise RuntimeError(
            "AUTO-DATA-START / AUTO-DATA-END markers not found in macro/index.html"
        )
    replacement = render_indicators_js_block(items)
    updated = AUTO_BLOCK_PATTERN.sub(lambda _match: replacement, content, count=1)
    index_path.write_text(updated, encoding="utf-8")


def build_sitemap_xml(
    items: list[dict[str, Any]],
    sitemap_path: Path = SITEMAP_PATH,
) -> None:
    """Generate deterministic sitemap.xml for the macro sub-site."""
    latest_date = "2026-12-17"
    dated = [str(item.get("date", "")) for item in items if item.get("date")]
    if dated:
        latest_date = max(dated)

    url_entries: list[tuple[str, str, str, str]] = [
        (f"{BASE_URL}/", latest_date, "daily", "1.0"),
    ]
    for item in items:
        rel_url = str(item.get("url", "")).lstrip("/")
        if not rel_url:
            continue
        post_date = str(item.get("date", latest_date))
        url_entries.append((f"{BASE_URL}/{rel_url}", post_date, "monthly", "0.8"))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, lastmod, changefreq, priority in url_entries:
        lines.extend(
            [
                "  <url>",
                f"    <loc>{xml_escape(loc)}</loc>",
                f"    <lastmod>{xml_escape(lastmod)}</lastmod>",
                f"    <changefreq>{changefreq}</changefreq>",
                f"    <priority>{priority}</priority>",
                "  </url>",
            ]
        )
    lines.append("</urlset>")
    sitemap_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """Entry point for rebuilding macro/index.html and macro/sitemap.xml."""
    items = load_index_items()
    update_index_html(items)
    build_sitemap_xml(items)
    print(f"Rebuilt macro index and sitemap with {len(items)} entry(ies).")


if __name__ == "__main__":
    main()
