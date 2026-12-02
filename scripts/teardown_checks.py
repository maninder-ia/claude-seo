#!/usr/bin/env python3
"""seo-teardown step 7: free live checks on the site and each rival, merged with the MCP numbers.

Usage:
    teardown_checks.py <run-folder>

Reads ``run.json``, ``rivals.json``, ``serp.json``, ``targets.json`` and ``mcp.json``;
writes ``teardown.json``. For the site and each rival it fetches the ranking page and
reads, with no paid API:

* on-page HTML: title, meta description, canonical, H1, headings, schema types, FAQ
  schema, internal links, image alt text, word count, keyword use
* AI crawler access: nine AI crawler tokens evaluated against ``robots.txt`` with the
  RFC 9309 matcher from ``agentic_check.py``, plus ``/llms.txt``
* structure: sitemap size, top folders, topical URLs, depth, linked from the homepage
  (sitemaps are read by ``sitemap_discovery.py``, which rejects DOCTYPE and caps sizes)

Every fetch goes through ``url_safety`` (public addresses only, DNS pinned, bodies
capped), and runs one request at a time because the DNS pin is process-wide. Every row
is a difference between sites, never a cause.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from agentic_check import is_allowed, parse_robots, select_group  # noqa: E402
from sitemap_discovery import discover_sitemaps  # noqa: E402
from teardown_common import AI_BOTS, emit, fail, load, query_terms, safe_get, save  # noqa: E402

SITEMAP_URL_CAP = 6000
MAX_HEADINGS = 80


def origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def words(text: str) -> list[str]:
    return re.findall(r"\w+", (text or "").lower())


def num(v):
    if v in (None, ""):
        return None
    try:
        return float(v) if "." in str(v) else int(v)
    except (TypeError, ValueError):
        return None


# ---------- on-page ----------

def schema_types(soup) -> tuple[list[str], int]:
    types, blocks = [], 0
    for s in soup.find_all("script", type="application/ld+json"):
        blocks += 1
        try:
            data = json.loads(s.string or "")
        except Exception:  # noqa: BLE001
            types.append("(invalid JSON-LD)")
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                t = x.get("@type")
                if t:
                    types.extend(t if isinstance(t, list) else [t])
                stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
            elif isinstance(x, list):
                stack.extend(x)
    return sorted(set(map(str, types))), blocks


def onpage(url: str, terms: list[str]) -> dict:
    r = safe_get(url, timeout=25)
    if r["error"] or r["status"] is None or r["status"] >= 400:
        return {"error": f"fetch failed ({r['error'] or r['status']})"}
    soup = BeautifulSoup(r["text"], "html.parser")

    def meta(**kw):
        tag = soup.find("meta", attrs=kw)
        return tag.get("content") if tag else None

    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    canon_tag = soup.find("link", rel="canonical")
    canon = canon_tag.get("href") if canon_tag else None
    final = r["final_url"] or url
    heads = [(int(h.name[1]), " ".join(h.get_text(" ").split())) for h in soup.find_all(re.compile("^h[1-4]$"))]
    types, blocks = schema_types(soup)
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()
    text = soup.get_text(" ")
    host = urlparse(final).netloc.removeprefix("www.")
    links = [urljoin(final, a.get("href")) for a in soup.find_all("a", href=True)]
    internal = [u for u in links if urlparse(u).netloc.removeprefix("www.") == host]
    imgs = soup.find_all("img")
    tl, low = title.lower(), text.lower()
    h1s = [t for lvl, t in heads if lvl == 1]
    md = meta(name="description") or ""
    return {
        "final_url": final, "status": r["status"], "html_kb": round(len(r["text"].encode("utf-8")) / 1024),
        "title": title, "title_len": len(title), "title_has_terms": sum(t in tl for t in terms),
        "meta_description": md, "meta_description_len": len(md),
        "canonical": canon,
        "canonical_self": bool(canon) and urljoin(final, canon).rstrip("/") == final.rstrip("/"),
        "robots_meta": meta(name="robots"), "og_title": bool(meta(property="og:title")),
        "og_image": bool(meta(property="og:image")),
        "h1": h1s, "h1_count": len(h1s), "h2_count": sum(1 for lvl, _ in heads if lvl == 2),
        "h3_count": sum(1 for lvl, _ in heads if lvl == 3), "headings": heads[:MAX_HEADINGS],
        "schema_types": types, "schema_blocks": blocks, "has_faq_schema": "FAQPage" in types,
        "internal_links": len(internal), "internal_unique": len({u.split("#")[0] for u in internal}),
        "external_links": len(links) - len(internal),
        "images": len(imgs), "images_with_alt": sum(1 for i in imgs if (i.get("alt") or "").strip()),
        "raw_words": len(words(text)),
        "has_term_in_raw": all(t in low for t in terms) if terms else None,
        "term_mentions": sum(low.count(t) for t in terms),
    }


# ---------- agentic / GEO ----------

def robots(base: str) -> dict:
    """Evaluate each AI crawler token against /robots.txt (RFC 9309 matching)."""
    r = safe_get(urljoin(base, "/robots.txt"), timeout=20)
    if r["error"] or r["status"] is None or r["status"] >= 500:
        reason = r["error"] or f"HTTP {r['status']}"
        return {"found": False, "reachable": False, "error": reason,
                "bots": {b: "unknown (robots.txt unreachable)" for b in AI_BOTS}}
    if r["status"] >= 400:  # RFC 9309: a 4xx robots.txt means no restrictions
        return {"found": False, "reachable": True, "bots": {b: "allowed (no robots.txt)" for b in AI_BOTS}}
    parsed = parse_robots(r["text"])
    bots = {}
    for bot in AI_BOTS:
        sel = select_group(parsed, bot)
        src = {"named": "own rule", "star": "via *"}.get(sel["matched"], "no rule")
        bots[bot] = f"{'allowed' if is_allowed(sel['rules'], '/') else 'blocked'} ({src})"
    return {"found": True, "reachable": True, "bots": bots}


def llms_txt(base: str) -> dict:
    r = safe_get(urljoin(base, "/llms.txt"), timeout=20, max_bytes=500_000)
    ok = bool(r["status"] == 200 and "<html" not in r["text"][:500].lower() and len(r["text"]) > 20)
    return {"found": ok, "bytes": len(r["text"]) if ok else 0}


# ---------- structure ----------

def structure(base: str, page_url: str, terms: list[str]) -> dict:
    disc = discover_sitemaps(base, expand=True, max_children=20, sample_size=SITEMAP_URL_CAP)
    files = [f for f in (disc.get("expanded") or {}).get("files", []) if f.get("valid")]
    page_files = [f for f in files if f.get("kind") != "sitemapindex"]
    total = sum(f.get("url_count") or 0 for f in page_files)
    sample = []
    for f in page_files:
        sample.extend(f.get("sample_urls") or [])
    sample = sample[:SITEMAP_URL_CAP]
    paths = [urlparse(u).path for u in sample]
    folders = Counter((x.strip("/").split("/")[0] or "(home)") for x in paths)
    key = [t for t in terms if len(t) > 2][:2] or terms[:1]
    topical = [u for u in sample if key and all(t in u.lower() for t in key)]
    linked = False
    home = safe_get(base, timeout=20)
    if home["status"] is not None and home["status"] < 400 and not home["error"]:
        hs = BeautifulSoup(home["text"], "html.parser")
        tp = urlparse(page_url).path.rstrip("/") or "/"
        hurl = home["final_url"] or base
        linked = tp == "/" or any((urlparse(urljoin(hurl, a["href"])).path.rstrip("/") or "/") == tp
                                  for a in hs.find_all("a", href=True))
    return {"sitemap_found": total > 0, "sitemap_files": len(files), "sitemap_urls": total,
            "sampled_urls": len(sample), "top_folders": folders.most_common(8),
            "topical_urls": len(topical), "topical_examples": topical[:6],
            "page_depth": len([p for p in urlparse(page_url).path.split("/") if p]),
            "page_linked_from_home": linked}


def shared_topics(rival_heads: list, you_heads: list) -> list[str]:
    """Heading words used by at least two rivals that the site's headings never use."""
    def toks(heads):
        out = set()
        for _, t in heads:
            out |= {w for w in words(t) if len(w) > 3 and not w.isdigit()}
        return out
    y = toks(you_heads)
    c: Counter = Counter()
    for h in rival_heads:
        c.update(toks(h) - y)
    need = 2 if len(rival_heads) > 1 else 1
    return sorted(w for w, k in c.items() if k >= need)[:40]


# ---------- main ----------

def build(run: str) -> dict:
    cfg, rv, serp = load(f"{run}/run.json"), load(f"{run}/rivals.json"), load(f"{run}/serp.json", {})
    tg, m = load(f"{run}/targets.json"), load(f"{run}/mcp.json", {})
    if not (cfg and rv):
        raise ValueError(f"missing run.json or rivals.json in {run}")
    if not tg:
        raise ValueError("run teardown_prepare.py first (targets.json is missing)")
    kw, terms = cfg["primary"], query_terms(cfg["primary"])
    types, ms = m.get("page_types") or {}, m.get("sites") or {}
    aio = {(d or "").removeprefix("www.") for d in serp.get("ai_overview_refs") or []}
    pack = serp.get("local_pack") or []

    sites = []
    for t in tg["sites"]:
        d = ms.get(t["root"]) or {}
        base = origin(t["url"])
        rb = robots(base)
        rd, nf = num(d.get("referring_domains")), num(d.get("referring_domains_nofollow"))
        g = d.get("gbp") or {}
        name = (g.get("name") or t["brand"] or "").lower()
        sites.append({
            "role": t["role"], "root": t["root"], "brand": t["brand"], "url": t["url"],
            "position": t["position"], "live_position": t.get("live_position"),
            "page_type": types.get(t["url"]),
            "onpage": onpage(t["url"], terms),
            "agentic": {"robots": rb, "llms_txt": llms_txt(base),
                        "in_ai_overview": any(x == t["root"] or x.endswith("." + t["root"]) for x in aio),
                        "llm_mentions": num(d.get("llm_mentions"))},
            "backlinks": {"rank": num(d.get("rank")), "referring_domains": rd,
                          "spam_score": num(d.get("spam_score")),
                          "dofollow_share": round(1 - (nf or 0) / rd, 2) if rd else None,
                          "page_referring_domains": num(d.get("page_referring_domains"))},
            "structure": structure(base, t["url"], terms),
            "speed": {k: num(d.get(k)) for k in ("performance", "lcp_ms", "cls")},
            "site_metrics": {"created": d.get("created"), "brand_volume": num(d.get("brand_volume")),
                             "etv": num(d.get("etv"))},
            "gbp": {**{k: g.get(k) for k in ("name", "city", "category", "claimed")},
                    **{k: num(g.get(k)) for k in ("extra_categories", "rating", "reviews", "photos", "services")},
                    "in_pack": any(name and (name in (p.get("title") or "").lower()
                                            or (p.get("title") or "").lower() in name) for p in pack)},
        })

    rows = [{**x, "page_type": types.get(x["url"], "other")} for x in tg["rows"]]
    gap = m.get("link_gap") or {}
    gp = m.get("chatgpt") or {}
    srcs = [d.removeprefix("www.") for d in gp.get("sources") or []]
    roots = [s["root"] for s in sites]
    you = sites[0]
    return {
        "site": cfg["site"], "brand": cfg["brand"], "keyword": kw,
        "location": cfg["location_name"], "serp_location": cfg["serp_location"],
        "matrix": {"keywords": rv["keywords"], "you": rv["you"]["positions"],
                   "rivals": [{k: x[k] for k in ("root", "beats", "ranked", "avg", "positions")} for x in rv["rivals"]],
                   "others": [{k: x[k] for k in ("root", "kind", "beats", "avg")} for x in rv.get("others") or []]},
        "serp": {"rows": rows, "features": serp.get("features") or [], "local_pack": pack,
                 "type_counts": Counter(x["page_type"] for x in rows).most_common()},
        "sites": sites,
        "link_gap": {"total": num(gap.get("total")),
                     "items": [{"domain": i.get("domain"), "rank": num(i.get("rank")), "spam": num(i.get("spam"))}
                               for i in gap.get("items") or []][:15]},
        "chatgpt": {"sources": srcs, "mentioned": gp.get("mentioned") or {},
                    "cited": {r: any(d == r or d.endswith("." + r) for d in srcs) for r in roots}},
        "shared_topics": shared_topics([s["onpage"].get("headings") or [] for s in sites[1:]],
                                       you["onpage"].get("headings") or []),
        "calls": m.get("calls"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    a = ap.parse_args(argv)
    run = a.run.rstrip("/\\")
    try:
        out = build(run)
    except ValueError as exc:
        fail(str(exc))
    save(f"{run}/teardown.json", out)
    failed = [s["root"] for s in out["sites"] if s["onpage"].get("error")]
    emit({"run": run, "wrote": f"{run}/teardown.json",
          "sites": [{"root": s["root"], "role": s["role"], "url": s["url"],
                     "onpage_ok": not s["onpage"].get("error"),
                     "robots_reachable": s["agentic"]["robots"].get("reachable"),
                     "sitemap_urls": s["structure"]["sitemap_urls"]} for s in out["sites"]],
          "pages_that_failed_to_fetch": failed})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
