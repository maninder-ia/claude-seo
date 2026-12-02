# What the teardown checks and how it scores them

About 35 checks in seven areas, computed by `teardown_report.py` from `teardown.json`.
Each row compares the site ("you") with the three rivals (A, B, C).

| Area | Check | Better when |
|---|---|---|
| Google Business Profile | Google reviews | higher |
| | Google rating | higher |
| | Business categories (primary + extra) | higher |
| | Photos on the profile | higher |
| | Services listed | higher |
| | In the map pack for the main keyword | yes |
| Authority and brand | Referring domains (site) | higher |
| | Domain rank (DataForSEO, 0 to 1000) | higher |
| | Referring domains (ranking page) | higher |
| | Brand-name searches per month | higher |
| | Domain age (years) | higher |
| | Dofollow share | higher |
| | Backlink spam score | lower |
| | Estimated organic visits per month | context only |
| On-page SEO | Title uses the keyword, 30 to 65 chars | yes |
| | Meta description length | higher |
| | Self-referencing canonical | yes |
| | Exactly one H1 | yes |
| | Schema types on the page | higher |
| | FAQ schema | yes |
| | Images with alt text | higher |
| Content | Words in the HTML (not rendered) | context only |
| | Headings (H1 to H4) | higher |
| | Keyword terms in the text | higher |
| | Internal links on the page | higher |
| Pages and structure | Pages in the sitemap | higher |
| | Clicks deep (URL folders) | context only |
| | Linked from the homepage | yes |
| Agentic SEO / GEO | AI crawlers allowed (of 9) | higher |
| | llms.txt file | yes |
| | Mentions in Google AI answers | higher |
| | Named in ChatGPT's answer | yes |
| Speed | Lighthouse performance score | higher |
| | Largest paint | lower |
| | Layout shift | lower |

## Status rules

Numbers within 5% of each other count as level, so a gap is never declared over noise.

- `all`: every rival with data is clearly ahead of the site.
- `most`: more than half are ahead.
- `some`: at least one is ahead, not most.
- `lead`: the site is clearly ahead of every rival.
- `even`: nobody is clearly ahead.
- `thin`: only one rival had data. Do not lean on it.
- `ctx`: context row, or the site has no value for it.

A value that could not be collected is `n/a` and is left out of the comparison, never
scored as zero. The AI crawler row is `n/a` when `robots.txt` could not be reached,
because an unreadable file is not the same as everything being blocked.

## How the free checks read the web

- **On-page:** the ranking page's raw HTML (no JavaScript rendering). "Words in the HTML"
  therefore understates script-built pages; say so when a rival is a single-page app.
- **AI crawlers:** nine tokens (GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot,
  Claude-SearchBot, PerplexityBot, Google-Extended, CCBot, Applebot-Extended) evaluated
  with the RFC 9309 matcher from `agentic_check.py` (longest match, wildcards, group
  merging). For the full 13-agent matrix, content signals and Markdown access use
  `/seo agentic`.
- **Sitemap size:** read by `sitemap_discovery.py` (DOCTYPE rejected, sizes capped).
  Folder and topical counts come from a sample of up to 6000 URLs, so they are lower
  bounds on very large sites.
- **Shared topics:** heading words at least two rivals use that the site's headings
  never do. A prompt for content ideas, not a ranking factor.
