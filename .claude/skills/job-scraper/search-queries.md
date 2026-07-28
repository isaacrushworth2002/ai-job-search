# Job Search Source Registry & Query Strategy

Isaac's targets: London-based (or remote-UK) early-stage / AI-native engineering roles. This file is the single source of truth for **where** we search, **how** we reach each source, and **what** we query.

**Coverage rule:** every scrape run must iterate the full registry below and report, per channel, what it hit and what failed (see SKILL.md Step 5). No source is silently skipped. If a channel fails (no API key, not logged in, portal down), that is stated in the run output, not hidden.

The Danish portal skills under `.agents/skills/` (Jobindex, Jobbank, Jobdanmark, Jobnet) are **not** relevant to this UK search and are ignored.

---

## Access mechanisms (how we reach a source)

Sources are reached one of five ways, most robust first:

1. **CLI portal (bun)** — structured, paginated, unattended. Currently: LinkedIn (`.agents/skills/linkedin-search`).
2. **Public API, no key** — ATS boards (Greenhouse / Lever / Ashby), Hacker News "Who is hiring", RemoteOK, WeWorkRemotely. Free, unattended, precise.
3. **Keyed API** — Adzuna and Reed. Free keys, stored in `job_scraper/config.json` (gitignored). Broad structured UK volume. If a key is missing, skip the channel and report "no key configured".
4. **Claude in Chrome** — drives Isaac's real browser with his logged-in sessions, for login-walled / bot-protected boards. **First-class channel: lean on it every run** (Isaac's stated preference). Claude never logs in, enters credentials, or solves CAPTCHAs — if a board needs auth and isn't already logged in, pause and ask Isaac.
5. **Google `site:` WebSearch** — last-resort fallback only, for sources above that failed or have no better interface.

---

## Source registry

| Source | Mechanism | Auth | Priority | Signal for founding/AI/London | Notes |
|--------|-----------|------|----------|-------------------------------|-------|
| LinkedIn | 1 CLI (+4 Chrome for deeper filters) | none (CLI) | High | High | Paginate 3+ pages/query. Chrome for logged-in-only filters. |
| Company ATS boards | 2 API | none | **Highest** | Very high, precise | Greenhouse/Lever/Ashby JSON. Enumerate the target seed list below. |
| Hacker News "Who is hiring" | 2 API | none | High | Very high (startup/AI) | Monthly thread via Algolia. Huge volume, filter hard. |
| RemoteOK / WeWorkRemotely | 2 API/RSS | none | Medium | Medium (remote-heavy) | Cheap add. JSON/RSS feeds. |
| Otta / Welcome to the Jungle | 4 Chrome | login | **High** | **Highest** — best-tagged for Isaac | Otta merged into WTTJ. Logged-in filters are excellent. |
| YC Work at a Startup | 4 Chrome | login | High | Very high (Series A and earlier) | Login required. |
| Wellfound | 4 Chrome | login/bot | Medium | High, equity disclosed | Bot-walled without a session. |
| Indeed | 4 Chrome | soft login | Medium | High volume, **low signal** for founding roles | Noisy; filter aggressively. Keyed-API alternative: Adzuna aggregates much of the same. |
| Adzuna | 3 keyed API | free key | Medium | High volume, broad UK net | Indeed-scale volume, structured. Needs `config.json` key. |
| Reed | 3 keyed API | free key | Medium | Medium, broad UK | UK generalist. Needs `config.json` key. |
| WorkInStartups | 5 WebSearch | none | Low | Medium (UK startups) | No API; `site:` search. |
| Cord | 4 Chrome | login | Low | Medium (UK tech) | Optional. |
| **Glassdoor** | 4 Chrome | login | **Research only** | Low for sourcing | **Do not use for sourcing** — use for company research (reviews, salary) during `/apply`. |

---

## Mechanism recipes

### Mechanism 2 — Public APIs (no key)

**Company ATS boards.** For each company in the target seed list, resolve its board slug (WebSearch "<company> greenhouse OR lever OR ashby careers" if unknown) and fetch:
- Greenhouse: `https://boards-api.greenhouse.io/v1/boards/<slug>/jobs`
- Lever: `https://api.lever.co/v0/postings/<slug>?mode=json`
- Ashby: `https://api.ashbyhq.com/posting-api/job-board/<slug>` (or `https://jobs.ashbyhq.com/<slug>`)
Keep only London / Greater London / UK / Remote-UK engineering roles matching the query categories. Skip Staff/Principal/Director/EM-only and pure-ML-research / C++/Rust/Go/embedded roles.

**Hacker News "Who is hiring".** Find the current thread, then pull and filter its comments:
- Latest thread: `http://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring` → take the most recent (posted ~1st of the month). **Use `search_by_date`, not `search`** — the plain `search` endpoint ranks by relevance and hands back a thread two years stale, which silently scrapes the wrong month (hit on the 2026-07-22 run).
- Comments: `http://hn.algolia.com/api/v1/search?tags=comment,story_<ID>&hitsPerPage=1000` (paginate with `&page=N`). Each `comment_text` is one posting. Keep London/UK/Remote engineering roles in Isaac's categories.

**RemoteOK:** fan out over tag queries — `https://remoteok.com/api?tag=<t>` for `python, engineer, backend, full-stack, javascript, ai, react, typescript, dev`, then union. **Do not use the bare `https://remoteok.com/api`** — it returns a generic 100-row feed with essentially no engineering roles (verified 2026-07-22: zero). Filter for remote-UK/EU/worldwide. **WeWorkRemotely:** RSS lives at `https://weworkremotely.com/categories/remote-<category>-jobs.rss` (e.g. `remote-programming-jobs.rss`), not the bare category path.

### Mechanism 3 — Keyed APIs (free key required)

Keys live in `job_scraper/config.json` (gitignored). If the file or a key is missing, skip that channel and report it.
- **Adzuna:** `https://api.adzuna.com/v1/api/jobs/gb/search/1?app_id=<ID>&app_key=<KEY>&what=<query>&where=London&max_days_old=14&results_per_page=50` (paginate the trailing `/1` → `/2` → `/3`).
- **Reed:** `https://www.reed.co.uk/api/1.0/search?keywords=<query>&locationName=London&distanceFromLocation=15` with HTTP Basic auth (API key as username, blank password).

### Mechanism 4 — Claude in Chrome (first-class, every run)

Drive Isaac's logged-in browser through the login-walled boards, in priority order: **Otta/WTTJ → YC Work at a Startup → Wellfound → Indeed** (Cord optional). Per board:
1. Navigate to the board's search/filter page.
2. If not logged in, pause and ask Isaac to log in (never authenticate on his behalf, never solve CAPTCHAs).
3. Apply filters: location London / Greater London / Remote-UK, role = each query category, recency = last 14 days.
4. `read_page` the results, extract each listing (title, company, url, location, date), paginate through the visible pages.
5. Deduplicate against `jobs.json` as usual.
Glassdoor is **not** a sourcing board — skip it here.

**Otta / WTTJ — never advance the swipe deck.** The deck's "next" control is not a passive skip: it fires a `CreateJobReaction` mutation with `direction: false`, which persists a **negative** reaction against Isaac's real account and hides that job from his future recommendations. On 2026-07-22 a scrape run advanced ~15–20 cards this way before the network capture revealed what the button did. Read Otta **only** through the read-only `jobRecommendations` GraphQL query across the theme filters, and never click through the deck UI. More generally on Chrome boards: scraping is read-only. Do not click any control that records a preference, saves, applies, dismisses, or otherwise mutates account state — if a control's effect is not obviously read-only, capture the network call before using it, or don't use it.

### Mechanism 5 — WebSearch fallback

Only for sources above that failed or lack a better interface (e.g. WorkInStartups). Use the `site:` query strings from the query categories.

**Known WebSearch-channel limits (observed 2026-07-28):**
- **Google's WTTJ/Otta index is badly stale** — 21 of 24 indexed WTTJ postings fetched were already "Job no longer available", including several strong-fit ones. **Never treat a WTTJ search hit as an open role without fetching it**, and expect a ~90% kill rate. The live WTTJ search endpoint is login-walled, so mechanism 4 with a logged-in session is the only reliable route.
- **WorkInStartups rate-limits hard** — every fetch returned HTTP 429 with `Retry-After: 3600`. If its coverage matters, re-run that source an hour later rather than retrying in-run.
- **Cord cannot be reached by WebFetch at all** — `cord.co` 301s to `cord.com` and renders listings client-side, so a fetch returns the page title and nothing else. This is structural, not throttling: Cord needs mechanism 4 (Chrome), never mechanism 5.
- `startup.jobs` returns 403 on every fetch.

---

## Company target seed list (for ATS + Chrome)

London / UK AI-native and climate-energy startups. Refresh as targets evolve.

**AI-native:** ElevenLabs, Synthesia, PolyAI, Wayve, Faculty, Robin AI, Luminance, Legora, Lakera, Humanloop, Speechmatics, PhotoRoom, Cleo, Tractable, Causaly, Aveni, Cambrian, Nscale, Isomorphic Labs, Poolside, Lovable, Granola, n8n, Multiverse, Builder.ai, Stability AI.
**AI labs / tooling (Priority 4 FDE):** Anthropic, OpenAI, Cohere, Cursor, Cognition, Sierra, LangChain, Mistral.
**Climate / energy (Priority 5 — Isaac's strongest domain fit; keep this list at parity with the AI-native list, not as an afterthought):** Octopus Energy, Kraken Technologies, Kaluza, Amp X, **Gigaton (formerly Carbon Re)**, Field, Kettel, Boundless, Cuvva, Zenobe, Gridcog, Axle Energy, Carbon Chain, Fuse Energy, Amber Electric, MeanderX (Orbio Earth), Breathe Battery Technologies, Zendo, Materiom, Watershed, Sylvera, CUR8, Cervest, Pledge, Nautilus Labs, Sero, Elmhurst Energy, Zero Carbon Farms, Ostrom, myenergi, Wondrwall, Loop Energy, Piclo, Modo Energy.

**Verified ATS slugs** (resolved 2026-07-22, saves a WebSearch per company): lever `octoenergy`, ashby `krakentech`, greenhouse `kaluza`, greenhouse `carbonchain`, greenhouse `materiom`, ashby `watershed`, ashby `sylvera`, greenhouse `modoenergy`, workable `fuseenergy`, ashby `gigaton`, pinpoint `field`, workable `gridcog`, ashby `ostrom`, lever `amberelectric`.

**Verified ATS slugs — AI side** (resolved 2026-07-28): ashby `elevenlabs`, `synthesia`, `wayve` (greenhouse `wayve` is also genuine), `faculty`, `legora`, `photoroom`, `tractable`, `causaly`, `poolside`, `lovable`, `granola`, `n8n`, `multiverse`, `openai`, `cohere`, `cursor`, `cognition`, `sierra`, `langchain`; greenhouse `polyai`, `speechmatics`, `isomorphiclabs`, `stabilityai`, `anthropic`. **Dotted slugs (non-obvious, would not be guessed):** ashby `lakera.ai`, ashby `mistral.ai`.

**Slug false positives — do not use** (same word, wrong company; verified by job content): greenhouse `axle` = Axle Informatics, a US biotech; ashby `fuse` = a US fusion-hardware firm; ashby `amber` = a German AI firm; greenhouse `watershed` = a US bioinformatics firm; ashby `arbor` = a US company (all 2026-07-22); greenhouse `cleo` = "Cleo (US)", a US family-benefits firm, **not** Cleo AI the fintech; greenhouse `lovable` = an unrelated Italian-language board, use ashby `lovable` (both 2026-07-28). Always confirm a resolved slug's job content matches the intended company before keeping its postings.

**Greenhouse gotchas.** Greenhouse's list endpoint exposes no salary, so a kept role needs a detail-page fetch to recover the pay range. Its `content` field is **double HTML-escaped** — unescape twice before parsing.

**No reachable ATS** (probed across greenhouse/lever/ashby/workable/recruitee/personio/teamtailor/pinpoint — reach these via LinkedIn/Chrome instead). Added 2026-07-28: Nscale, Cambrian, and Cleo AI (its `cleoai` greenhouse board 404s on the API even though the public job links work). From 2026-07-22: Amp X, Kettel, Boundless, Cuvva, Zenobe, Axle Energy, Orbio Earth, Breathe Battery, Zendo, CUR8, Cervest, Pledge, Nautilus Labs, Sero, Elmhurst Energy, Zero Carbon Farms, myenergi, Wondrwall, Tessellate, Cocoa, and Piclo (careers page states it is not hiring). On the AI side: Robin AI (Ashby board deleted), Luminance (no detectable ATS), Humanloop (acquired, board gone), Aveni (Zoho Recruit, no public JSON).

---

## Query categories (what to search)

Combine each with a location term where the source supports it (`London`, `Greater London`, `UK`, `Remote UK`).

### Priority 1: Founding / Product Engineer at London startups (primary)
`"founding engineer"`, `"founding software engineer"`, `"first engineer" startup`, `"product engineer" startup`

**Also run the title-variant queries** — the four phrases above are exact-phrase matches on keyword channels (LinkedIn/Adzuna/Reed), so a role titled anything else is invisible even when it is squarely a founding role. A real miss (2026-07-24): "Founding **Backend Leader**" (Calliere Group, via Jack & Jill) matched none of the four and never surfaced. Add: `"founding backend"`, `"founding full-stack"` / `"founding fullstack"`, `"founding backend engineer"`, `"founding lead"` OR `"founding leader"`, `"founding" "backend"`, `"lead engineer" startup`, `"first backend"`. The pattern to cover is **"founding" + any of {engineer, backend, full-stack, lead, leader, developer}** and **"first" + {engineer, backend, hire}** — a startup will label the same first-hire role with any of these.

### Priority 2: AI / LLM Engineer (LLM as the core product)
`"AI engineer"`, `"LLM engineer"`, `"applied AI engineer"`, `"agentic" engineer`, `Claude OR "Anthropic API" engineer`

### Priority 3: Software / Full-Stack at early-stage startups
`"full-stack engineer" Python React`, `"software engineer" Python FastAPI`, `"backend engineer" Python startup`

### Priority 4: AI-lab Forward Deployed / Solutions Engineer (lower priority)
`"forward deployed engineer"`, `"solutions engineer" LLM`, `"applied engineer" (Anthropic OR OpenAI OR Cohere)`

### Priority 5: Climate / Energy tech (domain overlap with SMART — run this at FULL breadth, not a token three queries)
This is Isaac's strongest domain-fit sector and was historically under-queried relative to the AI categories, which skewed the whole funnel toward AI. Give it the same query weight as Priority 2. Run **all** of:
`"software engineer" energy`, `"software engineer" climate`, `"backend engineer" energy`, `"full-stack engineer" climate`, `"product engineer" energy`, `"python engineer" energy`, `"software engineer" renewable`, `"software engineer" (solar OR grid OR battery OR EV)`, `"software engineer" carbon`, `"software engineer" sustainability`, `"software engineer" (Octopus OR Kraken OR Kaluza)`, `"founding engineer" climate`

### Coverage balance rule (read before every run)
The keyword-steered channels (Adzuna, Reed, LinkedIn) return exactly what they are asked, so the query mix *is* the funnel: a run weighted 5 AI categories to 1 climate category produces a shortlist that looks like the market is all AI when it is really just the queries. Keep the AI (P2/P4) and climate (P5) categories at rough parity in both query count and effort. When reporting coverage in Step 5, note the split of new jobs by sector so drift is visible and correctable, not hidden.

If Isaac specifies a focus area, present that category first but still run the others so nothing leaks.

---

## Location filter

- **Ideal:** London (Zones 1–3), fully remote UK, or hybrid with a London office.
- **Acceptable:** Greater London, hybrid 1–3 days in London.
- **Borderline:** hybrid 4+ days in a non-London UK city (flag it).
- **Too far:** fully in-office 5 days/week outside London; visa-restricted EU/US-only roles.

## Date filter

Only jobs posted within the last 14 days, or with an application deadline not yet passed. If the date is unknown, include it but flag "date unknown".

## Employment-type filter (hard)

**Permanent full-time roles only.** Isaac has no interest in contract work. Drop, at the scrape stage, anything that is:
- day-rate / hourly contract, "outside IR35" / "inside IR35", umbrella, or limited-company engagements
- fixed-term contracts (FTC), interim, temp, or maternity/paternity cover
- part-time, freelance, consultancy-by-the-day, or internships

Where a source exposes an employment-type parameter, set it: Adzuna `&full_time=1&permanent=1`, Reed `&fullTime=true&permanent=true&contract=false&temp=false`, LinkedIn `--jobtype F`, YC WaaS `jobType=fulltime`. Where it does not, filter on the title and posting text — a day rate (e.g. "£600-700 per day"), an IR35 reference, or a stated month duration is a reliable contract signal.

A permanent role that merely *mentions* a probation period is still permanent — do not drop it.

## Config & keys

Keyed-API channels read `job_scraper/config.json` (gitignored; see `config.example.json`):
```json
{ "adzuna": { "app_id": "", "app_key": "" }, "reed": { "api_key": "" } }
```
- **Adzuna** free key: register at `developer.adzuna.com` → app_id + app_key.
- **Reed** free key: register at `reed.co.uk/developers` → API key.
Isaac registers and pastes the keys himself (Claude does not create accounts or enter credentials). If `config.json` is absent, the Adzuna/Reed channels are skipped and reported as "no key configured".
