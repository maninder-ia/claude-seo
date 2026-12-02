# Known DataForSEO data quirks

Load before interpreting results. These come from running the teardown against real
sites; each one has produced a wrong conclusion when ignored.

- **Labs vs live.** Keyword positions come from DataForSEO Labs (stored national
  results). The live results page for one location can look quite different. Use Labs
  positions to pick rivals, and the live page for page types and the map pack.
- **Page one only.** The MCP SERP usually returns page one only (about 9 or 10 organic
  results). Do not report "not in the top 20" from it.
- **Backlink gaps.** `backlinks_bulk_pages_summary` omits fields for pages with no
  links: treat a missing field as 0.
- **Business listings.** `business_data_business_listings_search` returns branches and
  individual staff listings too: take the listing with the most reviews for each domain.
  A main listing can be missing; search by `title` if so.
- **Link gap.** `backlinks_domain_intersection` with several targets returns sites
  linking to all of them. Most are spam; keep the recognisable ones and record the spam
  score. The list is where to pitch, not a ranking claim.
- **AI mentions.** `llm_mentions` `mentions` = Google AI answers mentioning the domain.
  Never compare one site's total with another's co-citation count.
- **Lighthouse.** The MCP Lighthouse runs a desktop profile and fails on some sites.
  Retry once, then leave null. Do not compare it with field data from CrUX.
- **Small markets.** Traffic and volume estimates are thin for small non-English
  markets. SERP and backlink data stay solid; say which numbers are thin.
- **National brands.** A national brand among the rivals explains itself by scale; it is
  not a like-for-like benchmark.
- **Estimates, not Google.** Positions, links and traffic are DataForSEO estimates, not
  Google's index. Every row is a difference between sites, not proof of cause.
