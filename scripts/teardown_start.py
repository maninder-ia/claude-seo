#!/usr/bin/env python3
"""seo-teardown step 2: create the run folder. Free, no network.

Usage:
    teardown_start.py --site example.com --brand "Example Lending" \
        --kw "mortgage lender south carolina=260" --kw "fha lenders in south carolina=260" \
        [--location "United States"] [--serp-location "South Carolina,United States"] \
        [--language en]

The FIRST --kw is the primary keyword (the one torn down in detail); give 5 to 10 in
total. Format is "keyword=monthly_volume"; the volume is optional.

Creates ``<site-slug>-teardown/run.json`` in the current directory and prints JSON
with the run folder and the next DataForSEO MCP call to make.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from teardown_common import emit, fail, normalize_site, save, slugify  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True, help="the site being torn down, e.g. example.com")
    ap.add_argument("--brand", help='business name as searchers type it, e.g. "Example Lending"')
    ap.add_argument("--kw", action="append", required=True,
                    help='"keyword=volume", repeat 5 to 10 times; the first is the primary keyword')
    ap.add_argument("--location", default="United States", help="country for Labs and volume data")
    ap.add_argument("--serp-location", help='live SERP location, e.g. "South Carolina,United States"')
    ap.add_argument("--language", default="en")
    ap.add_argument("--out-dir", default=os.getcwd(), help="parent folder for the run (default: cwd)")
    a = ap.parse_args(argv)

    kws, seen = [], set()
    for k in a.kw:
        name, _, vol = k.partition("=")
        name = name.strip().lower()
        if not name or name in seen:
            continue
        seen.add(name)
        kws.append({"keyword": name, "volume": int(vol) if vol.strip().isdigit() else None})
    if not kws:
        fail("no usable --kw given")
    if not 2 <= len(kws) <= 15:
        # 5 to 10 is the target; fewer than 2 cannot show a pattern, more than 15 wastes credit.
        fail(f"{len(kws)} keywords given; use 5 to 10 (minimum 2, maximum 15)")

    site = normalize_site(a.site)
    if not site or "." not in site:
        fail(f"could not read a domain from --site {a.site!r}")
    run = os.path.join(os.path.abspath(a.out_dir), f"{slugify(site)}-teardown")
    os.makedirs(run, exist_ok=True)
    cfg = {
        "site": site, "brand": (a.brand or site.split(".")[0]).strip(), "keywords": kws,
        "primary": kws[0]["keyword"], "location_name": a.location,
        "serp_location": a.serp_location or a.location, "language_code": a.language,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    save(os.path.join(run, "run.json"), cfg)
    emit({
        "run": run, "config": cfg,
        "next": {
            "mcp_tool": "dataforseo_labs_google_serp_competitors",
            "arguments": {"keywords": [k["keyword"] for k in kws], "location_name": a.location,
                          "language_code": a.language, "limit": 30},
            "then": f"write {os.path.join(run, 'competitors.json')} and run teardown_rivals.py",
        },
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
