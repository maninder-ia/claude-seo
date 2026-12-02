#!/usr/bin/env python3
"""seo-teardown step 1: list the keywords in a saved ranked-keywords MCP result. Free.

Usage:
    teardown_kwlist.py <saved-result-file> [--blog] [--limit N]

Input is the file Claude Code saves when ``dataforseo_labs_google_ranked_keywords``
returns more text than fits in context (JSON, optionally preceded by prose). Output is
JSON rows (volume, position, keyword, path) sorted as DataForSEO returned them. Blog,
news and guide URLs are hidden unless --blog, because the teardown wants commercial
keywords. Use the rows to pick 5 to 10 keywords for the run.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from urllib.parse import urlparse

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from teardown_common import emit, fail  # noqa: E402

BLOG_PATH = re.compile(r"/(blog|news|articles?|guides?|learn|resources)(/|$)")


def extract_items(text: str) -> list:
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object found in the file")
    data = json.loads(text[start:])
    items = data.get("items") or (data.get("result") or [{}])[0].get("items") or []
    if not isinstance(items, list):
        raise ValueError("unexpected ranked-keywords shape: items is not a list")
    return items


def rows_from(items: list, show_blog: bool = False) -> list[dict]:
    rows = []
    for it in items:
        try:
            k, s = it["keyword_data"], it["ranked_serp_element"]["serp_item"]
            path = urlparse(s.get("url") or "").path or "/"
            if not show_blog and BLOG_PATH.search(path):
                continue
            rows.append({"volume": (k.get("keyword_info") or {}).get("search_volume") or 0,
                         "position": s.get("rank_group"), "keyword": k["keyword"], "path": path})
        except (KeyError, TypeError, AttributeError):
            continue  # a malformed item is skipped, not fatal
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--blog", action="store_true", help="include blog, news and guide URLs")
    ap.add_argument("--limit", type=int, default=0, help="print at most N rows (0 = all)")
    a = ap.parse_args(argv)
    try:
        with open(a.file, encoding="utf-8") as fh:
            items = extract_items(fh.read())
    except (OSError, ValueError) as exc:
        fail(f"cannot read {a.file}: {exc}")
    rows = rows_from(items, a.blog)
    emit({"total_items": len(items), "shown": len(rows[: a.limit] if a.limit else rows),
          "keywords": rows[: a.limit] if a.limit else rows})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
