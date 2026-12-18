"""Deterministic data sorter and sitemap.xml builder for SentryRadar Macro."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

ROOT_DIR = Path(__file__).resolve().parent.parent
INDEX_DATA_PATH = ROOT_DIR / "data" / "posts_index.json"
SITEMAP_PATH = ROOT_DIR / "sitemap.xml"

BASE_URL = "https://sentryradar.github.io/macro"


def load_index_items(path: Path = INDEX_DATA_PATH) -> list[dict[str, Any]]:
    """Load and deterministically sort macro index items newest-first."""
    if not path.exists():
        return []
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = payload.get("items", [])
    items.sort(
        key=lambda item: (str(item.get("date", "")), str(item.get("id", ""))),
        reverse=True,
    )
    return items


def save_sorted_index(
    items: list[dict[str, Any]],
    path: Path = INDEX_DATA_PATH,
) -> None:
    """Persist sorted macro cards to data/posts_index.json."""
    path.write_text(
        json.dumps({"items": items}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def build_sitemap_xml(
    items: list[dict[str, Any]],
    sitemap_path: Path = SITEMAP_PATH,
) -> None:
    """Generate deterministic sitemap.xml for the card-first macro archive."""
    latest_date = "2026-12-17"
    dated = [str(item.get("date", "")) for item in items if item.get("date")]
    if dated:
        latest_date = max(dated)

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        "  <url>",
        f"    <loc>{xml_escape(f'{BASE_URL}/')}</loc>",
        f"    <lastmod>{xml_escape(latest_date)}</lastmod>",
        "    <changefreq>daily</changefreq>",
        "    <priority>1.0</priority>",
        "  </url>",
        "</urlset>",
    ]
    sitemap_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """Entry point for sorting macro data JSON and rebuilding sitemap.xml."""
    items = load_index_items()
    save_sorted_index(items)
    build_sitemap_xml(items)
    print(f"Sorted macro index and rebuilt sitemap with {len(items)} entry(ies).")


if __name__ == "__main__":
    main()
