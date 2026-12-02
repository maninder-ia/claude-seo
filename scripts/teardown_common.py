#!/usr/bin/env python3
"""Shared helpers for the seo-teardown skill (rival teardown on DataForSEO MCP data).

Ported from REA SEO (github.com/NicoSKOOL/rea-seo, MIT, Copyright (c) 2026
Nicolas Gorrono / AI Ranking) and adapted to claude-seo conventions: every
network request goes through ``url_safety`` (SSRF and DNS-rebinding safe,
size-bounded), and no DataForSEO credentials are read here. DataForSEO data
arrives through the MCP connector, written to the run folder by Claude.

This module is imported by the other ``teardown_*.py`` scripts. It has no CLI.
"""
from __future__ import annotations

import json
import os
import re
import sys
from urllib.parse import urlparse

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from url_safety import (  # noqa: E402
    URLSafetyError,
    decode_body,
    read_bounded,
    safe_requests_get,
)

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131 Safari/537.36 claude-seo-teardown/1.0")
MAX_BODY = 2_000_000

PLATFORMS = {"youtube.com": "video", "tiktok.com": "video", "reddit.com": "forum", "quora.com": "forum",
             "facebook.com": "platform", "instagram.com": "platform", "linkedin.com": "platform",
             "x.com": "platform", "twitter.com": "platform", "medium.com": "platform",
             "github.com": "platform", "wikipedia.org": "platform", "substack.com": "platform",
             "pinterest.com": "platform"}
# Big directories and aggregators. They rank, but they are not "the competitor" a business can copy.
DIRECTORIES = {"yelp.com", "zillow.com", "realtor.com", "redfin.com", "bbb.org", "yellowpages.com",
               "angi.com", "homeadvisor.com", "thumbtack.com", "tripadvisor.com", "nerdwallet.com",
               "bankrate.com", "forbes.com", "lendingtree.com", "trustpilot.com", "mapquest.com",
               "nextdoor.com", "houzz.com", "indeed.com", "glassdoor.com", "amazon.com", "ebay.com",
               "wheree.com", "allmortgagedetail.com", "expertise.com", "birdeye.com", "usnews.com",
               "wallethub.com", "yellowpages.net", "merchantcircle.com", "consumeraffairs.com",
               "investopedia.com", "cnet.com", "businessinsider.com", "money.com", "fool.com",
               "manta.com", "superpages.com", "foursquare.com", "clutch.co", "g2.com", "capterra.com",
               "apple.com", "google.com", "local-real-estate.com", "duciary.com", "morty.com"}
PAGE_TYPES = ["homepage", "location page", "service page", "directory listing", "list article",
              "article", "tool / rates", "forum / social", "video", "other"]
STOP = {"the", "a", "an", "for", "to", "of", "and", "in", "on", "with", "how", "what", "is",
        "best", "vs", "your", "my", "i", "you", "it", "by", "at", "or", "do", "does", "near", "me"}
# The nine AI crawler tokens compared in the Agentic SEO / GEO area.
AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot",
           "PerplexityBot", "Google-Extended", "CCBot", "Applebot-Extended"]


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def root(domain: str) -> str:
    d = (domain or "").lower().split(":")[0]
    d = d.removeprefix("www.").removeprefix("m.")
    parts = d.split(".")
    if len(parts) > 2 and len(parts[-2]) <= 3 and len(parts[-1]) == 2:  # co.uk, com.au
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def root_of_url(url: str) -> str:
    return root(urlparse(url).netloc)


def normalize_site(value: str) -> str:
    """Bare registrable domain from a domain or URL the user typed."""
    v = (value or "").strip()
    v = re.sub(r"^https?://", "", v, flags=re.I).split("/")[0]
    return root(v)


def kind_of(r: str) -> str:
    for k, v in PLATFORMS.items():
        if r == k or r.endswith("." + k):
            return v
    if r in DIRECTORIES:
        return "directory"
    if re.search(r"\.(gov|edu|mil)(\.[a-z]{2})?$", r):
        return "institution"
    return "web"


def guess_page_type(url: str, kind: str, title: str = "") -> str:
    """First guess only. Claude corrects it in mcp.json after reading the titles."""
    path = urlparse(url).path.lower().rstrip("/")
    t = (title or "").lower()
    if kind == "video":
        return "video"
    if kind in ("forum", "platform"):
        return "forum / social"
    if re.match(r"(the )?(top|best) ?\d*", t) and kind != "web":
        return "list article" if re.search(r"/(blog|news|article)", path) else "directory listing"
    if kind == "directory":
        return "directory listing"
    if not path:
        return "homepage"
    if re.search(r"/(blog|news|articles?|guides?|learn|resources|insights)(/|$)", path):
        return "list article" if re.match(r"(the )?(top|best) ", t) else "article"
    if re.search(r"/(locations?|branch(es)?|areas?|cities|city|offices?|near-me)(/|$)", path):
        return "location page"
    if re.search(r"(calculator|rates?)(/|$|-)", path):
        return "tool / rates"
    return "service page"


def query_terms(q: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", q.lower()) if t not in STOP]


def load(path: str, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False, default=str)


def emit(payload: dict) -> None:
    """Print the script result as JSON on stdout (the claude-seo script contract)."""
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))


def fail(message: str, code: int = 1) -> "NoReturn":  # type: ignore[name-defined]  # noqa: F821
    """Report an error as JSON on stdout and exit non-zero."""
    emit({"error": message})
    raise SystemExit(code)


def safe_get(url: str, timeout: int = 20, max_bytes: int = MAX_BODY) -> dict:
    """GET ``url`` through url_safety and return a small, JSON-safe record.

    Public addresses only (``CLAUDE_SEO_LOCAL_TARGETS`` is ignored): teardown URLs
    come from live SERP data and rival sites, so none of them is an operator-chosen
    local target. Redirects are validated hop by hop, the body is size-capped, and
    a network failure becomes ``error`` rather than an exception.
    """
    rec = {"url": url, "status": None, "final_url": None, "headers": {}, "text": "",
           "truncated": False, "error": None}
    try:
        resp = safe_requests_get(url, timeout=timeout, public_only=True, stream=True,
                                 allow_redirects=True, headers={"User-Agent": UA})
        try:
            raw, too_large = read_bounded(resp, max_bytes)
        finally:
            resp.close()
    except URLSafetyError as exc:
        rec["error"] = f"blocked by url_safety: {exc}"[:300]
        return rec
    except Exception as exc:  # noqa: BLE001  network errors are findings, not crashes
        rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
        return rec
    headers = {k.lower(): v for k, v in resp.headers.items()}
    rec.update(status=resp.status_code, final_url=resp.url, headers=headers, truncated=too_large,
               text=decode_body(raw, headers.get("content-type", "")).lstrip("﻿"))
    return rec
