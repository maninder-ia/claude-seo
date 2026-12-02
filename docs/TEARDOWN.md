# Rival Teardown Guide (`/seo teardown`)

`/seo teardown <domain>` answers one question: **why is this site being outranked, and by
whom?** It checks 5 to 10 keywords, finds the three businesses that beat the site most
often, compares all four across about 35 checks, and writes a report and an action plan.

Ported from [REA SEO](https://github.com/NicoSKOOL/rea-seo) by Nico Gorrono / AI Ranking (MIT).
Every finding is a **difference between sites, not proof of why Google ranks one higher**.

## When to use it (and when not)

| You want | Use |
|---|---|
| Why a site loses to specific competitors, across many areas at once | `/seo teardown` |
| A full audit of your own site | `/seo audit` |
| One area in depth (links, local, AI visibility, schema) | `/seo backlinks`, `/seo local`, `/seo geo`, `/seo schema` |
| Watch for regressions after fixes ship | `/seo drift baseline` |

## 1. Before you start

| Requirement | Why | How to check |
|---|---|---|
| Claude SEO installed | The skill and scripts | `/seo doctor` |
| Runtime set up once | Bundled Python tools run in a managed environment | `/seo setup` |
| Node.js on your `PATH` (22+ for the MCP server) | The budget hook and the DataForSEO MCP server run on it | `node --version` |
| A DataForSEO account with credit | All paid data. A run is about 25 to 40 calls, roughly **$1 to $2** | [app.dataforseo.com](https://app.dataforseo.com) |
| The DataForSEO MCP connected | Claude makes the paid calls through it | `/seo dataforseo serp test query` returns results |

Connect DataForSEO with the bundled extension (it asks for your DataForSEO username and
API password; setup steps are in `extensions/dataforseo/docs/DATAFORSEO-SETUP.md`):

```bash
./extensions/dataforseo/install.sh        # Windows: extensions\dataforseo\install.ps1
```

If the DataForSEO connector is already connected in your Claude app, the teardown uses
its tools directly; the tool-name prefix (`mcp__dataforseo__`, `mcp__DataForSEO__`) does
not matter.

### Trying this branch before it is released

From a clone of the branch, start Claude Code with the plugin loaded from that folder:

```bash
git clone -b feat/seo-teardown https://github.com/maninder-ia/claude-seo
claude --plugin-dir ./claude-seo
```

Then run `/seo setup` once. (Plugin flags change between Claude Code versions; if
`--plugin-dir` is rejected, check `claude --help`.)

## 2. Run it

Open Claude Code **in the folder where you want the results saved**, then:

```
/seo teardown mysite.com
/seo teardown mysite.com "home appraiser virginia beach" "appraisal company norfolk"
```

Claude asks once for what it is missing: the business name, the country, and for a
local business the city or state it serves. Then it works through these steps:

| Step | What happens | Cost |
|---|---|---|
| Quote | Tells you the cost and asks for a yes before spending anything | free |
| 1. Keywords | Pulls the keywords the site already ranks for and picks 5 to 10 commercial ones | 1 call |
| 2-3. Rivals | Finds who is ahead on most keywords and picks three | 1 call |
| 4. Results page | Reads the live Google page for the main keyword and each site's ranking page | up to 5 calls |
| 5-6. Collect | Backlinks, traffic, speed, domain age, brand searches, AI mentions, Business Profiles | about 25 calls |
| 7. Live checks | Fetches each ranking page, `robots.txt`, `llms.txt`, sitemaps | free |
| 8-10. Report | Scores everything, writes the plan, builds the package | free |

**Two moments worth watching:**
- *After step 1*, check the keyword list. It should be money terms (service + place), not blog topics.
- *After step 3*, check the three rivals. Claude should prefer like-for-like businesses over
  national brands, banks and directories. If it picked wrong, say which to use instead.

## 3. What you get

Everything lands in `{domain}-teardown/` in your current folder:

| File | Use it to |
|---|---|
| `package/report.html` | See the comparison and the plan (also shown as an artifact where available) |
| `package/ACTION_PLAN.md` | Work through the plan as a checklist |
| `package/data/keywords.csv` | Positions for every keyword, you and each rival |
| `package/data/scores.csv` | Every check, you and each rival |
| `package/data/page_one.csv`, `gbp.csv` | The results page by page type; the Business Profile comparison |
| `package/data/link_gap.csv` | Sites linking to all rivals but not to you, with columns to log outreach |
| `package/data/baseline.json` | Today's numbers, for measuring progress later |
| `teardown-<slug>.zip` | The package as one file |

To act on it, drag the `package` folder into Claude and say:
*work through ACTION_PLAN.md one step at a time.*

### Reading the results

- **All rivals ahead**: the strongest evidence. Build the plan here.
- **Most rivals ahead**: worth a look.
- **You lead**: not where the gap is. Do not spend time here.
- **Thin**: only one rival had data. Do not lean on it.
- **n/a**: not collected (a call failed or the page could not be fetched). It is never scored as zero.
- A national brand among the rivals explains itself by scale. Benchmark against the like-for-like ones.

## 4. Cost control

The existing DataForSEO guardrails apply. Claude checks each endpoint before its first call
and the plugin hook logs spend.

```
/seo dataforseo costs today                                    # what you have spent
/seo dataforseo costs config --mode threshold --threshold 0.50 # ask before any call over $0.50
```

If a call is `blocked`, your daily budget would be exceeded: raise it deliberately or stop.
The exact charge is always in your DataForSEO dashboard.

## 5. Re-checking after the fixes

Run the teardown again in about 30 days. Compare the new `data/baseline.json` with the
old one (keep the old run folder, or copy it first). Ask Claude: *compare these two
baseline.json files and tell me which gaps closed.* There is no automatic diff.

## 6. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "DataForSEO tool not available" | The MCP is not connected or Claude was not restarted. Run `/seo dataforseo serp test query`. |
| "Runtime is not ready" | Run `/seo setup`, then retry. |
| A site shows `n/a` on every on-page check | The page could not be fetched (bot protection, timeout, or a blocked address). The run reports it under `pages_that_failed_to_fetch`; say so in your read of the results. |
| Lighthouse numbers are `n/a` | The MCP Lighthouse times out on some sites. Claude retries once, then leaves it empty. |
| Business Profile is empty for a rival | No listing was matched to that domain. Claude can search again by business name. |
| "no business site outranks this site" | The keywords are too narrow or the site already leads. Use wider keywords, or name rivals yourself. |
| Wrong rivals | Tell Claude which three to use; it reruns `teardown_rivals.py <run> --rivals a.com,b.com,c.com`. |
| Words in the HTML look low for a rival | Checks read raw HTML, not rendered JavaScript. Script-built pages look smaller than they are. |

### Running the free half by hand

Every script prints JSON and can be run on its own, which helps when a run stops midway.
Collected DataForSEO data lives in `{domain}-teardown/mcp.json`, so you can fix a value
there and rerun from step 7 without paying again:

```bash
./scripts/claude-seo run teardown_checks.py  mysite-com-teardown   # live checks
./scripts/claude-seo run teardown_report.py  mysite-com-teardown   # score + report
./scripts/claude-seo run teardown_export.py  mysite-com-teardown   # package
./scripts/claude-seo run teardown_open.py    mysite-com-teardown   # open in a browser
```

(Plugin installs use `"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" run ...` instead.)

## 7. Limits

- Positions, links and traffic are DataForSEO estimates, not Google's index. Keyword positions
  are stored national results; the live page for one city can differ.
- It cannot see Google's click and engagement data, or how far each business is from the searcher.
- Only the ranking page and the homepage are read, not the full internal link graph.
- Traffic and volume estimates are thin for small non-English markets.
- It never copies a rival's content. Copy the strategy, not the text.
