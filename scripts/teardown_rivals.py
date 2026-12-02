#!/usr/bin/env python3
"""seo-teardown step 3: find who really outranks the site across the keyword set. Free.

Usage:
    teardown_rivals.py <run-folder> [--rivals a.com,b.com,c.com]

Reads ``competitors.json`` (written by Claude from
``dataforseo_labs_google_serp_competitors``):

    {"positions": {"domain.com": [12, 13, null, ...]}}

one position per keyword in ``run.json`` order, ``null`` where the domain does not rank.
Writes ``rivals.json`` and prints a JSON leaderboard: for every domain, how many keywords
it ranks ahead of the site. The three rivals are starred (``picked``); Claude should check
them and swap them with --rivals if a national brand, bank or directory made the cut.
"""
from __future__ import annotations

import argparse
import os
import sys

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from teardown_common import emit, fail, kind_of, load, root, save  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--rivals", help="comma-separated domains to use instead of the automatic top 3")
    a = ap.parse_args(argv)
    run = a.run.rstrip("/\\")
    cfg, comp = load(f"{run}/run.json"), load(f"{run}/competitors.json")
    if not cfg or not comp or not isinstance(comp.get("positions"), dict):
        fail(f"missing run.json or a valid competitors.json in {run}")
    kws = [k["keyword"] for k in cfg["keywords"]]
    n = len(kws)

    merged: dict[str, list] = {}  # root -> best position per keyword (subdomains folded in)
    for dom, pos in comp["positions"].items():
        r = root(dom)
        pos = (list(pos) + [None] * n)[:n]
        cur = merged.setdefault(r, [None] * n)
        merged[r] = [min(x for x in (c, p) if x is not None) if (c is not None or p is not None) else None
                     for c, p in zip(cur, pos)]

    site = cfg["site"]
    you = merged.get(site, [None] * n)
    rows = []
    for r, pos in merged.items():
        if r == site:
            continue
        ranked = [p for p in pos if p is not None]
        beats = sum(1 for p, y in zip(pos, you) if p is not None and (y is None or p < y))
        rows.append({"root": r, "kind": kind_of(r), "beats": beats, "ranked": len(ranked),
                     "avg": round(sum(ranked) / len(ranked), 1) if ranked else None, "positions": pos})
    rows.sort(key=lambda x: (-x["beats"], x["avg"] or 999))

    if a.rivals:
        picks = []
        for x in a.rivals.split(","):
            r = root(x.strip())
            if r and r != site and r not in picks:
                picks.append(r)
        if not picks:
            fail("--rivals named no usable domain (the site itself cannot be its own rival)")
        for p in picks:
            if p not in merged:
                rows.append({"root": p, "kind": kind_of(p), "beats": 0, "ranked": 0, "avg": None,
                             "positions": [None] * n})
        picks = picks[:3]
    else:
        picks = [x["root"] for x in rows if x["kind"] == "web" and x["beats"] > 0][:3]
    if not picks:
        fail("no business site outranks this site on these keywords; pick wider keywords or pass --rivals")

    by = {x["root"]: x for x in rows}
    save(f"{run}/rivals.json", {
        "keywords": cfg["keywords"], "you": {"root": site, "positions": you},
        "rivals": [by[p] for p in picks],
        "others": [x for x in rows if x["root"] not in picks and x["beats"] > 0][:10]})

    primary = cfg["primary"]
    emit({
        "run": run, "keywords": n, "site": site,
        "site_ranks_for": sum(p is not None for p in you),
        "leaderboard": [{"domain": x["root"], "kind": x["kind"], "ahead_of_you": x["beats"], "of": n,
                         "avg_position": x["avg"], "picked": x["root"] in picks} for x in rows[:18]],
        "picked": picks,
        "guidance": "Keep the business ahead most often, then prefer like-for-like businesses "
                    "(same kind of company, market and size) over national brands, banks, directories "
                    "or publishers. Change with --rivals a.com,b.com,c.com.",
        "next_mcp_calls": [
            {"id": "A", "tool": "serp_organic_live_advanced",
             "arguments": {"keyword": primary, "location_name": cfg["serp_location"],
                           "language_code": cfg["language_code"], "depth": 20}},
            {"id": "B", "tool": "dataforseo_labs_google_ranked_keywords",
             "note": "once for the site and once per rival; the page each ranks with for the primary keyword",
             "targets": [site] + picks,
             "arguments": {"limit": 1, "filters": [["keyword_data.keyword", "=", primary]],
                           "location_name": cfg["location_name"], "language_code": cfg["language_code"]}},
        ],
        "then": f"write {run}/serp.json and run teardown_prepare.py",
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
