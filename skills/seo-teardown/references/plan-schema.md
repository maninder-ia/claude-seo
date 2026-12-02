# Teardown file schemas and how to write the plan

Load this at step 4 (`serp.json`) and step 9 (`plan.json`).

## serp.json (step 4)

```json
{"features": ["local_pack", "people_also_ask"],
 "ai_overview_refs": ["domain.com"],
 "local_pack": [{"title": "Business name", "city": "Columbia, SC", "rating": 5.0, "reviews": 295}],
 "site_pages": {"example.com": {"url": "https://example.com/", "position": 12},
                "rival.com": {"url": "https://rival.com/locations/x", "position": 7}},
 "brands": {"rival.com": "Rival Business Name"},
 "organic": [{"position": 1, "url": "", "breadcrumb": "https://www.site.com/path",
              "website_name": "Site", "title": "Page title"}]}
```

- `organic`: every organic item, `position` = `rank_group`. Google wraps URLs in long
  `google.com/goto` links. Leave `url` empty and give `breadcrumb` as a plain URL (domain
  plus the path shown, "›" turned into "/"); `teardown_prepare.py` uses whichever resolves.
- `site_pages`: from the step 4B calls. Leave a site out if it has no result (its
  homepage is used).
- `brands`: each rival's business name as searchers would type it.
- `ai_overview_refs`: domains cited in the AI Overview on that results page, if any.

## plan.json (step 9)

```json
{"headline": "short verdict, max 12 words",
 "dek": "two sentences: who is ahead and on what, and where the site leads",
 "rival_note": "why these three; which are the realistic benchmark; what the keyword grid shows",
 "intent_note": "what the page types on page one mean for this site",
 "moves": [{"tag": "week|time|keep|dont", "title": "...", "body": "...",
            "evidence": "the numbers",
            "steps": ["3 to 4 concrete actions"], "done_when": "...",
            "watch": "<a row label copied exactly from scores.json>",
            "baseline": "today's value"}]}
```

Tags: `week` = do this week, `time` = takes time, `keep` = something the site leads on,
`dont` = something not worth copying.

## How to read the data before writing

- **Keyword grid first.** Where is the site behind, and what do those keywords have in
  common (a word it does not use, a service, a city)? Where is it already ahead?
- **`status` in scores.json:**
  - `all`: every rival is ahead. Strongest evidence; build moves on these.
  - `most`: more than half are ahead. Worth a look.
  - `lead`: the site beats every rival. Rule it out and say so.
  - `thin`: only one rival had data. Do not lean on it.
  - `even` / `some`: no pattern.
  - `ctx`: context only (not scored), such as estimated visits.
- **Page types.** If page one is mostly directories and list articles, the route is
  getting listed and the map pack, not out-optimising a homepage. If it is location or
  service pages and the site ranks with a homepage, the missing page is the move.
- **Map pack.** Compare reviews and categories with the rivals and with the businesses
  in the pack.
- A national brand among the rivals explains itself by scale. Benchmark targets on the
  like-for-like rivals and say so in a `dont` move.

## Rules

- 4 to 6 moves, ordered by impact. Every number checked against the JSON.
- No em dashes.
- Include a `keep` move for something the site leads on and a `dont` move for something
  not worth copying.
- If the gaps are small, say they are small.
- `watch` must be a row label copied exactly from `scores.json`; it is what a re-check
  compares against `baseline.json`.
- Every move is a difference to close or a strategy to adapt, never a claim about why
  Google ranks a rival. Never tell the user to copy a rival's text.
