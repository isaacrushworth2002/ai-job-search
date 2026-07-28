---
name: job-scraper
description: >
  Scrapes UK / London job sources for new positions matching your profile, across a tiered source
  registry (LinkedIn CLI, public APIs, keyed APIs, and login-walled boards via Claude in Chrome).
  Deduplicates across runs. Triggers on: job scrape, find jobs, search jobs, new jobs, job search, scrape jobs, /scrape
allowed-tools: Read, Write, Edit, Glob, Grep, Bash(bun --version), Bash(bun run .agents/skills/*/cli/src/cli.ts *), Bash(curl *), WebFetch, WebSearch, Agent, AskUserQuestion, mcp__claude-in-chrome__*
---

# Job Scraper

---

## How It Works

This skill searches a **tiered source registry** of UK / London job sources (defined in `search-queries.md`) using targeted queries based on your profile, deduplicates against previously seen jobs and the application tracker, and presents new matches with a quick fit assessment. Sources are reached via five mechanisms: LinkedIn CLI, public APIs (company ATS boards, Hacker News, RemoteOK), keyed APIs (Adzuna, Reed), Claude in Chrome for login-walled boards, and Google `site:` WebSearch as a fallback. Every run reports per-channel coverage so no source is silently skipped.

## Invocation

The user triggers this skill by saying things like:
- "Find new jobs"
- "Scrape for jobs"
- "Any new positions?"
- "/scrape"

Optional arguments:
- A focus area, e.g. "/scrape data science" or "/scrape geophysics"
- "broad" to run all search categories, e.g. "/scrape broad"

---

## Execution Steps

### Step 0: Load State

1. **State lives in `job_scraper/jobs.db` (SQLite), reached only through `tools/jobs.py`** - the single source of truth and the dedup ledger every other tool points at (`/rank`, `/apply`, `/answers`, `/cv`, `/apply-batch`). `job_scraper/jobs.json` and `job_search_tracker.csv` are **derived exports**; read them to grep, never write them. Build the dedup set by reading existing `key`/`url`/company+title from the DB (`python tools/jobs.py export` then read the JSON, or query `job_scraper/jobs.db` directly read-only).
2. Read `job_search_tracker.csv` to extract already-applied companies+roles
3. Read `search-queries.md` (this directory) for the search strategy

### Step 1: Search the source registry

Read `search-queries.md` for the registry and query categories. **Default is exhaustive: run every mechanism and every documented source, no "top-N" shortcut, no channel silently skipped.** Track a per-channel status (`ok` with a count, or `failed`/`skipped` with a reason) as you go, for the Step 5 coverage report. If the user gave a focus area, present that category first but still run the others so nothing leaks.

Run the mechanisms below in parallel where possible (dispatch `general-purpose` agents per channel, each writing a JSON array of `{title, company, url, location, date_or_deadline, source}` to a scratch file, so the main context stays clean). Collect every channel's results into one pool for Step 2.

**Mechanism 1 — LinkedIn CLI.** Confirm `bun --version`. Then for each query category run `.agents/skills/linkedin-search/cli/src/cli.ts search -q "<term>" -l "London, United Kingdom" --jobage 14 --page N --format json` across **at least 3 pages** per query (stop early only on an empty page). Non-zero exit: log and continue.

**Mechanism 2 — Public APIs (no key).** Fetch and filter, per the recipes in `search-queries.md`:
- **Company ATS boards** — for each company in the target seed list, hit its Greenhouse/Lever/Ashby JSON endpoint (resolve the slug via WebSearch if unknown). Highest-precision channel.
- **Hacker News "Who is hiring"** — find the current monthly thread via the Algolia API, pull its comments, filter to Isaac's London/UK/remote categories.
- **RemoteOK / WeWorkRemotely** — JSON/RSS feeds, filter for engineer/python/AI + remote-UK/EU.

**Mechanism 3 — Keyed APIs.** Read `job_scraper/config.json`. If present, query **Adzuna** and **Reed** per the recipes (paginate 3 pages). If the file or a key is missing, **skip and record "no key configured"** for that channel (do not fail the run).

**Mechanism 4 — Claude in Chrome (first-class, every run).** Drive Isaac's logged-in browser through the login-walled boards in priority order: **Otta / Welcome to the Jungle → YC Work at a Startup → Wellfound → Indeed** (Cord optional). Per board: navigate, apply London/remote + role + last-14-days filters, `read_page`, extract listings, paginate. **If a board is not logged in, pause and ask Isaac to log in — never authenticate for him, never solve CAPTCHAs.** Skip Glassdoor here (research-only). If Isaac is away / not logged in and cannot respond, record the board as "skipped: not logged in" and continue.

**Mechanism 5 — WebSearch fallback.** Only for sources that failed above or have no better interface (e.g. WorkInStartups). Use the `site:` query strings from `search-queries.md`.

### Step 2: Fetch & Parse

For each promising result from Step 1:
- Use `WebFetch` to retrieve the job posting page
- Extract: **job title**, **company**, **location**, **posting date** (or "recent"), **URL**, **key requirements** (brief), **application deadline** (if listed)
- Skip if the URL or company+title combo already exists in `jobs.json`
- Skip if the company+role already appears in `job_search_tracker.csv`

### Step 3: Quick Fit Assessment

For each new job, do a rapid fit check (NOT the full evaluation from `04-job-evaluation.md` - just a quick signal):

- **High match**: Role directly involves your core skills
- **Medium match**: Role is adjacent to your experience
- **Low match**: Role requires significant skills you lack

### Step 4: Deduplicate & Store

1. Write ALL fetched jobs to a scratch JSON array, then ingest them in one call: `python tools/jobs.py upsert --file <scratch>.json`. It inserts only genuinely new rows (skipping anything whose `key`/`url` or company+title already exists) and reports `added` / `skipped_duplicates`, so it is the dedup step as well as the write. It never touches an existing row's state, so a re-run can never clobber a rank or a claim. The heavy nested data (verbatim posting, requirements, form schema) is never stored here; it lives in the per-job folder that `detail_dir` points to once `/rank` hydrates the job. Each scratch entry uses this shape:
```json
{"key": "<url_or_company_title_key>", "company": "...", "title": "...", "url": "...", "location": "", "salary": "", "source": "linkedin|ats|hn|...", "first_seen": "YYYY-MM-DD", "status": "new", "rank_score": null, "rank_verdict": "", "rank_date": "", "detail_dir": null}
```
**Always populate `location` and `salary` when the source exposes them** (most ATS/aggregator feeds carry both as structured fields; LinkedIn carries location). Do not leave them blank when the data is right there in the fetched record. Two things break when they are dropped: (a) a blank `location` becomes a rank-time `loc FLAG` instead of a real pass/fail, so a US-only role can survive selection as if it were location-viable — this is exactly how the US NYC-hybrid Rockstar role (J0192) sat at a passing score with a blank location until it was checked by hand (2026-07-24); and (b) `salary` is a real column now, and comp is Isaac's #1 tiebreaker among gate-passing roles, so a dropped salary silently removes it from every downstream decision. `salary` is a verbatim string ("$150k-$225k + ~1% equity", "£120k-£150k + equity") — do not normalise or convert currency.

New jobs are added with `status: "new"` and `rank_score: null`; `/rank` fills the rank fields and re-sorts. Keep the file as a valid JSON array, one object per line, so each job stays greppable and the array re-parses. After appending, re-sort by `rank_score` descending (null scores last).
2. Only present jobs NOT already in `jobs.json` or the tracker.

### Step 5: Present Results

Lead with a **channel coverage report** so it is always clear where we searched and what failed, then the new jobs sorted by fit (high first):

```
## New Job Matches - YYYY-MM-DD

### Channel coverage
| Channel | Mechanism | Status | New jobs |
|---------|-----------|--------|----------|
| LinkedIn | CLI | ok | N |
| Company ATS boards | API | ok | N |
| Hacker News Who's Hiring | API | ok | N |
| RemoteOK / WWR | API | ok | N |
| Adzuna / Reed | keyed API | skipped: no key configured | 0 |
| Otta / WTTJ, YC, Wellfound, Indeed | Chrome | ok / skipped: not logged in | N |
| WebSearch fallback | WebSearch | ok | N |

Found X new positions (Y high, Z medium, W low match).

| # | Fit | Title | Company | Location | Deadline | URL |
|---|-----|-------|---------|----------|----------|-----|
| 1 | High | ... | ... | ... | ... | [Link](...) |

### High-Match Highlights
For each high-match job, add 2-3 bullet points:
- Why it matches your profile
- Key requirements to check
- Any red flags
```

After presenting, ask:
> "Want me to evaluate any of these in detail? Just give me the number(s)."

If the user picks a number, invoke the **job-application-assistant** skill workflow (fit evaluation first, then CV + cover letter if approved).

If the run found many new jobs (roughly 8+), also suggest `/rank` - it batch-scores all new postings against the full fit framework and returns a ranked shortlist, which beats eyeballing a long table. (`/rank` sets the `ranked` and `expired` status values in `jobs.json`; treat both as already-seen for dedup purposes.)

### Step 6: Update Tracker (Optional)

If the user decides to apply to any job, add a row to `job_search_tracker.csv`.

---

## Important Rules

1. **Never fabricate job postings.** Only present jobs actually returned by a CLI, API, browser page, or search result. A source that can't be reached is reported as failed, never guessed at.
2. **Respect deduplication.** Always check jobs.json AND job_search_tracker.csv before presenting.
3. **Focus on configured geographic area.** Skip jobs that require relocation or are clearly outside the London / remote-UK range.
4. **Only open positions.** Skip postings with expired deadlines or those marked as closed.
5. **Be efficient.** Pre-filter on titles/snippets before fetching full pages; run channels in parallel via agents; keep raw results in scratch files, not the main context.
6. **No silent skips.** Every registry channel appears in the Step 5 coverage report with `ok`/`failed`/`skipped` and a reason.
7. **Claude in Chrome is hands-off on auth.** Never log in, enter credentials, or solve CAPTCHAs on Isaac's behalf. If a board needs a login he hasn't done, pause and ask; if he's unavailable, mark it "skipped: not logged in" and move on.
8. **Never commit API keys.** Keys live only in `job_scraper/config.json`, which is gitignored. Claude does not create accounts or register for keys — Isaac does that and pastes them in.
