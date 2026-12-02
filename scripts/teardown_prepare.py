#!/usr/bin/env python3
"""seo-teardown step 5: resolve the live SERP, guess page types, list the MCP calls to make.

Usage:
    teardown_prepare.py <run-folder>

Reads ``run.json``, ``rivals.json`` and ``serp.json``. Google wraps result URLs in
``google.com/goto`` links; each one is followed through the SSRF-safe fetcher
(public addresses only, body discarded) and falls back to the breadcrumb when that fails.
Writes ``targets.json`` plus an ``mcp.json`` skeleton for Claude to fill in, and prints
JSON: the pages being compared, a first guess at each page-one result's page type, and
the exact DataForSEO MCP calls to make.
"""
from __future__ import annotations

import argparse
import os
import sys
from urllib.parse import urlparse

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from teardown_common import (  # noqa: E402
    emit, fail, guess_page_type, kind_of, load, root_of_url, safe_get, save,
)


def resolve(item: dict):
    """Return the real result URL, or None. Never fetches a non-Google URL."""
    url = item.get("url") or ""
    if url and "google." not in (urlparse(url).netloc or ""):
        return url
    if url:
        rec = safe_get(url, timeout=20, max_bytes=4096)
        final = rec.get("final_url")
        if final and "google." not in urlparse(final).netloc:
            return final
    bc = (item.get("breadcrumb") or "").split(" ")[0]
    return bc if bc.startswith("http") and "…" not in bc and "..." not in bc else None


def blank_site() -> dict:
    return {"rank": None, "referring_domains": None, "referring_domains_nofollow": None,
            "spam_score": None, "etv": None, "page_referring_domains": None,
            "performance": None, "lcp_ms": None, "cls": None, "llm_mentions": None,
            "created": None, "brand_volume": None,
            "gbp": {"name": None, "city": None, "category": None, "extra_categories": None,
                    "rating": None, "reviews": None, "photos": None, "services": None, "claimed": None}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    a = ap.parse_args(argv)
    run = a.run.rstrip("/\\")
    cfg, rv, serp = load(f"{run}/run.json"), load(f"{run}/rivals.json"), load(f"{run}/serp.json")
    if not (cfg and rv and serp):
        fail(f"missing run.json, rivals.json or serp.json in {run}")

    org = sorted(serp.get("organic") or [], key=lambda x: x.get("position") or 99)
    # Sequential on purpose: url_safety pins DNS process-wide and raises on concurrent fetches.
    urls = [resolve(it) for it in org]
    rows, unresolved = [], []
    for it, u in zip(org, urls):
        if not u:
            unresolved.append({"position": it.get("position"), "title": it.get("title")})
            continue
        r = root_of_url(u)
        rows.append({"position": it.get("position"), "url": u, "root": r, "kind": kind_of(r),
                     "title": it.get("title"), "website_name": it.get("website_name")})

    kw_list = [k["keyword"] for k in cfg["keywords"]]
    pidx = kw_list.index(cfg["primary"])
    pages, brands = serp.get("site_pages") or {}, serp.get("brands") or {}
    sites = []
    for role, r, labs in [("you", cfg["site"], rv["you"]["positions"])] + \
                         [("rival", x["root"], x["positions"]) for x in rv["rivals"]]:
        live = next((x for x in rows if x["root"] == r), None)
        pg = pages.get(r) or {}
        url = pg.get("url") or (live or {}).get("url") or f"https://{r}/"
        sites.append({"role": role, "root": r, "url": url,
                      "brand": cfg["brand"] if role == "you" else brands.get(r) or r.split(".")[0],
                      "position": pg.get("position") or labs[pidx],
                      "live_position": (live or {}).get("position")})

    save(f"{run}/targets.json", {"primary": cfg["primary"], "rows": rows, "sites": sites})
    types = {x["url"]: guess_page_type(x["url"], x["kind"], x["title"]) for x in rows}
    types.update({s["url"]: guess_page_type(s["url"], "web") for s in sites if s["url"] not in types})
    mcp_path = f"{run}/mcp.json"
    created = False
    if not os.path.exists(mcp_path):
        save(mcp_path, {"page_types": types, "sites": {s["root"]: blank_site() for s in sites},
                        "link_gap": {"total": None, "items": []},
                        "chatgpt": {"sources": [], "mentioned": {s["root"]: None for s in sites}},
                        "calls": 0})
        created = True

    roots, purls = [s["root"] for s in sites], [s["url"] for s in sites]
    rivals, loc = roots[1:], cfg["location_name"]
    brand_kws = [s["brand"].lower() for s in sites]
    calls = [
        {"n": 1, "tool": "backlinks_bulk_ranks", "arguments": {"targets": roots}, "fills": "rank"},
        {"n": 2, "tool": "backlinks_bulk_referring_domains", "arguments": {"targets": roots},
         "fills": "referring_domains, referring_domains_nofollow"},
        {"n": 3, "tool": "backlinks_bulk_spam_score", "arguments": {"targets": roots}, "fills": "spam_score"},
        {"n": 4, "tool": "backlinks_bulk_pages_summary", "arguments": {"targets": purls},
         "fills": "page_referring_domains (a missing field means 0)"},
        {"n": 5, "tool": "dataforseo_labs_bulk_traffic_estimation",
         "arguments": {"targets": roots, "location_name": loc}, "fills": "etv"},
        {"n": 6, "tool": "on_page_lighthouse", "arguments": {"url": "<each page above>"},
         "note": "one call per page; retry a timeout once, then leave null",
         "fills": "performance (score x 100), lcp_ms, cls"},
        {"n": 7, "tool": "domain_analytics_whois_overview",
         "arguments": {"filters": ["domain", "in", roots], "limit": len(roots)}, "fills": "created (YYYY-MM-DD)"},
        {"n": 8, "tool": "kw_data_google_ads_search_volume",
         "arguments": {"keywords": brand_kws, "location_name": loc}, "fills": "brand_volume"},
        {"n": 9, "tool": "ai_opt_llm_ment_agg_metrics",
         "arguments": {"target": [{"domain": "<root>"}], "platform": "google", "location_name": loc},
         "note": "once per site", "fills": "llm_mentions (total.platform[0].mentions, 0 if no items)"},
        {"n": 10, "tool": "business_data_business_listings_search",
         "arguments": {"filters": ["domain", "in", roots], "limit": 8},
         "fills": "gbp per site: the listing with the most reviews (name, city, category, "
                  "extra_categories count, rating, reviews, photos=total_photos, services count, claimed); "
                  "if a main listing is missing search again with title=<business name>"},
        {"n": 11, "tool": "backlinks_domain_intersection",
         "arguments": {"targets": rivals, "exclude_targets": [roots[0]], "limit": 15},
         "fills": "link_gap.total = total_count; items [{domain, rank, spam}] linking to ALL rivals, not you"},
        {"n": 12, "tool": "ai_optimization_chat_gpt_scraper",
         "arguments": {"keyword": cfg["primary"], "force_web_search": True},
         "fills": "chatgpt.sources (cited domains), chatgpt.mentioned[root] (brand or domain named)"},
    ]
    emit({
        "run": run, "mcp_json": mcp_path, "mcp_json_created": created,
        "pages_compared": [{"role": s["role"], "position": s["position"], "url": s["url"]} for s in sites],
        "page_one": [{"position": x["position"], "page_type_guess": types[x["url"]], "domain": x["root"],
                      "title": (x["title"] or "")[:80], "url": x["url"]} for x in rows],
        "unresolved": unresolved,
        "page_types_allowed": ["homepage", "location page", "service page", "directory listing",
                               "list article", "article", "tool / rates", "forum / social", "video", "other"],
        "mcp_calls": calls,
        "instructions": f"Run cost_check first (see SKILL.md), make these calls (about 25 incl. one Lighthouse "
                        f"per page), fill sites[<root>].<field> in {mcp_path}, set calls to the total MCP "
                        f"calls made in the whole run, leave null where a call fails, then run "
                        f"teardown_checks.py {run}",
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
