# /rank - Triage Scraped Jobs into a Ranked Shortlist

You are batch-scoring the jobs that `/scrape` has collected, so the user can decide where to spend `/apply` effort. `/scrape` finds and dedupes postings; `/apply` evaluates one at a time in depth. `/rank` is the bridge: it scores every new posting against the fit framework and returns a ranked shortlist.

`/rank` produces **triage scores**, not final evaluations. It scores from the posting text and the candidate profile only - no company research, no reviewer agent. `/apply`'s Step 1 evaluation (which adds company research) remains authoritative and always re-runs when the user applies.

Follow these steps **in order**.

---

## Step 0: Parse Input

`$ARGUMENTS` may contain:

- Nothing → rank all jobs with status `new` in `job_scraper/jobs.json`
- A focus area (e.g. `/rank data science`) → rank only jobs whose title or stored fit-notes match the focus
- `--all` → re-rank every job that has not been applied to, including previously ranked ones (useful after the profile changes)
- `--top <N>` → shortlist size (default 5)

---

## Step 1: Load State

1. **State lives in `job_scraper/jobs.db` (SQLite), reached only through `tools/jobs.py`** — the single source of truth for job state and applications. `job_scraper/jobs.json` and `job_search_tracker.csv` are **derived exports**: read them freely (grep, bulk analysis), but never write them, because the next `export` discards hand-edits. If the DB is missing or empty, tell the user to run `/scrape` first and stop.
   - Read the list: `python tools/jobs.py select --top 0` for candidates, `python tools/jobs.py stats` for the status breakdown, `python tools/jobs.py get <job_id>` for one job (e.g. `J0926`; the legacy `key` still works but is not a usable identifier, see below). For bulk read-only analysis over all 1000+ rows, querying `job_scraper/jobs.db` directly with `sqlite3`/Python is fine — it is reads that are cheap and writes that must be serialised.
   - **Identify every job by its `job_id`** (`J0926`), which `select` returns on every row. The legacy `key` is source-derived and comes in four incompatible shapes (bare LinkedIn numeric ids, full URLs, `ats-` slugs, and other), so it cannot be typed, said, or matched on. Every `jobs.py` command accepts a `job_id` wherever it accepts a key, resolves it first, and **fails loudly (exit 1, nothing written) rather than guessing** when an identifier is unknown or ambiguous.
   - Write results with the CLI: `rank-set <job_id> --score N --verdict "..." [--detail-dir path]`, `set-status <job_id> expired --note "..."`. Never rewrite the whole jobs.json array to persist a score; that is the lost-update race the DB exists to remove.
   - **`rank-set` only scores `new` and `ranked` rows — the guard is enforced in the tool (2026-07-22).** The UPDATE sets `status='ranked'`, so without a guard re-ranking a claimed (`drafting`/`drafted`) or submitted (`applied`) role would silently release the claim and drop it back into the selectable pool. `rank-set` now refuses: it returns `{"updated":0,"skipped":true,"status":"applied","reason":…}` and exits cleanly, leaving score and status untouched. `new` → `ranked` still works, so ranking a fresh scrape is unaffected. `--force` deliberately re-opens a terminal role. **Callers should still count and report skips** so a re-rank that silently covered fewer roles than expected is visible. Verified against `ranked`/`applied`/`skipped`/`drafting` rows.
   - When setting only `--detail-dir`, pass the role's EXISTING `--score` and `--verdict` back, or you will overwrite them with nulls.
   - **`rank_score` is a PURE FIT number. Never encode application/block state into it or into `rank_verdict`.** The one-live-application-per-company block is a property of *application state*, not fit, and it is enforced dynamically by `select` at selection time (it lists blocked roles under `blocked_open_company` and leaves their score alone). A scoring pass must therefore **never** force a blocked role's score to 0, add `gate FAIL` for a live application at the company, or write `BLOCKED: live application at …` into the verdict. Baking a dynamic condition into a static score buries a genuinely good role the moment the block is wrong or lifts — see `04-job-evaluation.md` § One-live-application, *Dex 2026-07-24* (a real 72 "Good Fit" sat invisible at 0 because a ranker wrote the block into the score that `select` was already handling correctly). Score fit; let `select` handle the block.
   - **Persist incrementally, not in one pass at the end.** Background scoring/hydration agents die silently (zero-byte transcripts, no completion notification — this happened five times on 2026-07-21/22). Have agents rewrite their result file after every single role, and have the orchestrator persist whatever has landed as each chunk reports. A crash then costs one role instead of sixty.
   - Regenerate the human-readable exports once at the end of the run: `python tools/jobs.py export --csv job_search_tracker.csv`.
2. Read `job_search_tracker.csv`. Build the exclusion set: any company+role already in the tracker is out of scope regardless of flags - it has been applied to or consciously tracked.
3. Select candidates: entries with status `new` (or all non-applied entries with `--all`), minus the exclusion set, filtered by the focus area if one was given.
4. If no candidates remain, say so ("Nothing new to rank - run /scrape to find fresh postings") and stop.
5. Read the scoring framework and profile **once**:
   - `.claude/skills/job-application-assistant/04-job-evaluation.md`
   - `.claude/skills/job-application-assistant/01-candidate-profile.md`

State how many jobs will be ranked before proceeding.

---

## Step 1.5: Liveness sweep on stale shortlist entries (MANDATORY, runs every invocation)

Postings expire while they sit in the list. A job is only verified live *at the moment it is ranked/hydrated* (Steps 2 and 4.5); a job ranked several days ago may have closed since, and nothing else re-checks it, so `/apply` can open a dead posting. This is worst during a backlog, when the top of the list holds entries that are days old. This sweep keeps the shortlist trustworthy.

Before scoring new jobs, select every entry that is **`status: ranked`, not in the tracker exclusion set, and stale** — where stale means `rank_date` (or `first_seen` if `rank_date` is missing) is more than **3 days** before today. If there are none, skip this step.

For the stale set, dispatch parallel `general-purpose` agents (~10 URLs per agent) that do ONE cheap liveness check per URL and return `{ "key": "...", "alive": true|false, "reason": "<why>" }`. The liveness check follows the **robust rules in `apply.md` Step 0** (a page that still renders is NOT proof of life — check for closed/expired/redirect-to-listing signals, and for LinkedIn/recruiter-fed postings check the apply path, not just that the description loads). Default to `alive: false` only on a positive dead signal; an ambiguous/unreachable fetch is reported as `"alive": null` (leave it ranked, flag it) rather than wrongly expiring a live job.

**LinkedIn POSTING TEXT is fetchable logged-out; only the APPLY STATE is walled (verified 2026-07-22).** Do not conflate the two. A `linkedin.com/jobs/view/<id>` page served to a logged-out client with a **browser User-Agent** contains the full description in `div.show-more-less-html__markup`:

```bash
curl -s -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36" "<url>"
# then extract div.show-more-less-html__markup
```

This was verified on 5 of 5 postings (199-8750 chars). **`WebFetch` fails where this succeeds** — LinkedIn serves it differently, which is the entire reason background agents appeared unable to read LinkedIn. So **agents CAN hydrate LinkedIn postings in parallel**; they do not need the user's logged-in Chrome for the description. Reserve Claude in Chrome for what genuinely needs the session: apply state, recruiter-repost detection, and Easy-Apply form schemas.

Two caveats: a short result (under ~400 chars) may be a logged-out teaser rather than the full post, so flag those for a browser pass instead of ranking off a stub; and this says nothing about whether the job is still open, which is the separate liveness question below.

**Transient empties are the norm, and are NOT expiry.** LinkedIn intermittently serves guests a stripped page with no description block. Across 484 fetches this hit roughly 20-30% on the first pass and **every single one recovered on a retry** after a short pause. So a missing description block means *retry*, never `expired`. Retry twice with a pause before recording any failure; an agent that expires jobs on a first-pass empty will wrongly kill a fifth of the board.

**The one definitive logged-out expiry signal** is a 301 redirect to `...?trk=expired_jd_redirect`. That is safe to act on and is the only LinkedIn dead-signal worth trusting without the logged-in session.

**Failure this prevents (2026-07-21/22).** 509 LinkedIn roles sat unhydrated and unrankable for a whole session on the belief that only an interactive browser could read them. The real blocker was the tool choice, not authentication.

**LinkedIn caveat (do not wrongly expire live LinkedIn jobs).** These background agents run non-interactively and cannot drive the user's logged-in Claude in Chrome, so they only have a logged-out `WebFetch`, which sees LinkedIn's login wall and CANNOT read the apply state. Therefore a LinkedIn (`linkedin.com/jobs/view/...`) entry is reported `"alive": null` (leave ranked, flag) UNLESS the logged-out fetch returns an *unambiguous* dead signal that survives the login wall (a hard 404, or a redirect to `/jobs/search`/a company listing). Never mark a LinkedIn job `false` merely because the fetch "found no open signal" — that is the login wall, not a closed posting. Real LinkedIn liveness confirmation, and the recruiter-repost / new-job-ID adoption, happen in `apply.md`'s interactive Chrome gate at `/apply` time, not here.

Update `job_scraper/jobs.json`: set `"status": "expired"` on every job that came back `alive: false`, and refresh `rank_date` to today on every job confirmed `alive: true` (so a job re-verified today is not re-swept tomorrow). Report the count of expired-on-sweep entries in Step 5's summary. Expired jobs drop out of the shortlist automatically when the array is re-sorted.

---

## Step 2: Pre-gate → Fetch-once → Score

**FETCH-ONCE IS MANDATORY, NOT A PREFERENCE. Every posting is fetched from the network exactly once per scrape cycle, written to `documents/applications/<slug>/job_posting.md`, and that file is the SINGLE SOURCE every later phase reads — scoring here, hydration in Step 4.5, and `/apply` at apply time. No phase re-fetches a posting whose `job_posting.md` already exists.** This is the rule; there is no "prefer", no "when convenient", no in-agent fetch-and-score variant. It exists because the old skill fetched the same posting up to three times (scrape → score → hydrate, each discarding it), which was the single largest source of wasted tokens in the pipeline (measured 2026-07-25). The cached file is the enforcement: if `job_posting.md` is present, re-fetching is not "discouraged", it is *pointless and forbidden*.

The order is fixed and matters (the old skill scored BEFORE it hydrated, so scoring could never read the cache — that ordering bug is why 3× happened):

**2a. Deterministic pre-gate (NO LLM, NO fetch).** Before spending a single agent or network call, kill the roles that a cheap script can reject with certainty, from the title and any text already in the scrape row:
- employment type: contract / day-rate / IR35 / umbrella / FTC / interim / temp / part-time / internship → drop.
- seniority: Staff / Principal / Director / VP / Head of / EM-only → drop.
- discipline/stack that is a hard title-level mismatch: Rust/Go/C++/embedded/native-mobile/QA/SRE/DevOps-only, sales/marketing/recruiter → drop.
- an office city in the title that is not London/Leeds and is clearly onsite → drop.
Record each drop with its reason as `status: expired` / `Excluded: <reason>` so it is never re-evaluated. Everything the pre-gate cannot decide from the title (which is most Stage-0 excludes — they need the body) passes through to the fetch. This step routinely removes 30–50% of a raw scrape at near-zero cost; do NOT send those roles to a scoring agent.

**2b. Fetch-once → `job_posting.md`.** For every pre-gate survivor, dispatch parallel `general-purpose` agents (~5–6 jobs each) whose ONLY job is to fetch the posting with the right per-source method and write it verbatim to `documents/applications/<slug>/job_posting.md`, then set the row's `detail_dir`. **Skip any role whose `job_posting.md` already exists (from a prior cycle or a duplicate row) — read it, do not re-fetch.** An agent that cannot fetch (bot-walled / dead) records the failure honestly and does not spin. Write incrementally (one role → one file → one result line) so a death costs one role.

**2c. Score from disk.** Dispatch scoring agents that **read `job_posting.md` from disk and never touch the network.** Because scoring is now decoupled from fetching, a rubric change re-runs 2c for free without re-fetching anything (the rubric changed four times on 2026-07-21/22 — each change used to re-fetch the whole board). Token-efficiency rules for the scoring agents:

- Pass each agent everything it needs **inline in the prompt** - the job list (job_id, title, company, and the `job_posting.md` path) and a compact scoring rubric extracted from the files you read in Step 1: the strong/moderate/weak skill match areas, direct/adjacent experience domains, behavioral thrive/drain factors, career goals, deal-breakers, and the location constraints. Do **not** make agents re-read the profile files, and do **not** make them fetch.
- Agents score **only from the cached posting text** — never from the title alone, never fabricated, never from a fresh fetch. If `job_posting.md` is absent or was recorded as a failed fetch in 2b, the role is `unscored` (leave it `new`), not guessed and not re-fetched here.
- **Consider a cheaper/faster model for this pass.** Triage-from-a-rubric against cached text is a small-model task; reserve the larger model for Step 4.5's employer-resolution and form-capture judgment. Set the scoring agents' model accordingly rather than inheriting the main model by default.
- **WebFetch is NOT the right fetcher for several major sources.** Use the per-source recipes in Step 4.5: ATS JSON APIs for Ashby/Greenhouse/Lever/Workable, `application/ld+json` for Reed/Adzuna, and **curl with a browser User-Agent for LinkedIn, WeWorkRemotely and RemoteOK, all of which 403 or return stripped pages to WebFetch.** Using WebFetch on LinkedIn is what made 509 roles look unfetchable for an entire session.
- **Check the Stage 0 hard-excludes in `04-job-evaluation.md` FIRST** — contract/FTC/part-time employment type, salary below floor, graduate level, an office city that contradicts the header, language or clearance requirements, and postings that are actually paid training courses. None are visible from a title; all are cheap to spot in the body; each ends the assessment immediately.
- **A comp-silent posting must be scored as `comp UNKNOWN (gate not applied)`, never as a plain gate PASS.** (Added 2026-07-23.) The comp gate is not satisfied by silence, it simply does not run, and a bare "[gate PASS]" makes a fit-only score look like a vetted one. Write the UNKNOWN marker into `verdict` so the number stays legible downstream. Equally, a value carrying **"estimated"/"est."** or a degenerate **0-0** range is NOT a figure: treat it as null (job-board estimates are banned as comp evidence in `04-job-evaluation.md`). Measured 2026-07-23: **72% of hydrated roles (664 of 923) have `salary: null`**, so this is the common case, not the edge case. *This is the Konduit failure: the same role scored 25 where the pay was published (£60-66k, below the hard floor) and 81 where it was not.*
- Scope is triage: posting text vs. rubric. **No company research, no salary lookup, no web searches** - that depth belongs to `/apply`.

Each agent returns a JSON array, one object per job:

```json
{
  "key": "<the job's key in jobs.json>",
  "status": "scored" | "expired",
  "scores": { "technical": 0-100, "experience": 0-100, "behavioral": 0-100, "career": 0-100 },
  "location": "PASS" | "FAIL" | "FLAG",
  "deadline": "YYYY-MM-DD" | null,
  "strengths": ["1-3 bullets, grounded in the posting text"],
  "gaps": ["1-3 bullets, honest"],
  "language": "<posting language>"
}
```

Scoring uses the dimension definitions from `04-job-evaluation.md` verbatim. The honesty rule applies to triage too: gaps are stated, never smoothed over, and a posting that is a poor fit gets a low score even if it looks prestigious.

---

## Step 3: Aggregate and Rank

Back in the main context, for each scored job:

1. Compute the overall score with the weighting from `04-job-evaluation.md` (Technical 30%, Experience 25%, Behavioral 15%, Career Alignment 30%; location is unweighted).
2. Map to the framework's verdict bands (Strong Fit 75+, Good Fit 60-74, Moderate Fit 45-59, Weak Fit 30-44, Poor Fit <30).
3. **Location veto:** `FAIL` excludes the job from the shortlist no matter the score - list it separately with the reason. A role is a location `FAIL` when it requires relocation OR **requires any in-office / hybrid time at an office outside London or Leeds** (per `04-job-evaluation.md` §4: those are the only two cities Isaac can be present in — "relocating to London" does not mean any UK city, so e.g. a Cambridge/Manchester/Oxford hybrid role FAILs). Fully-remote roles PASS wherever based. `FLAG` (e.g. heavy travel, or 5-day-onsite in London which only rubs a soft preference) stays in the ranking but carries a visible ⚠ marker for the user to judge.
4. **Deadline urgency:** a deadline within 7 days gets a 🔥 marker and wins ties. A deadline that has already passed moves the job to `expired`.

Sort by overall score (descending), urgency as tiebreaker.

---

## Step 4: Update State

Update each job's entry in `job_scraper/jobs.json` in place - these fields are additive to the entry's schema:

- Ranked jobs: set `"status": "ranked"` and set `"rank_score": <overall>`, `"rank_verdict": "<band>"`, `"rank_date": "YYYY-MM-DD"`
- Dead or past-deadline jobs: set `"status": "expired"`

After updating the entries, **re-sort the array by `rank_score` descending** (entries with no score sink to the bottom) and rewrite the file one compact JSON object per line (`[` on its own line, each entry on one line separated by commas, `]` on its own line). This keeps the top of the file as the live shortlist and keeps each job greppable as a single line. This persistence IS the shortlist - there is no separate shortlist file to write, and `/apply` reads its pick straight from here.

Do not modify `job_search_tracker.csv` - that file records applications, and `/rank` never applies. Re-running `/rank` is idempotent: already-`ranked` jobs are skipped unless `--all` re-scores them.

---

## Step 4.5: Hydrate every surviving candidate (MANDATORY — not the shortlist, not optional)

**Invariant: `ranked ⇒ hydrated`. A role that survives ranking is by definition an apply candidate, and an un-hydrated apply candidate is an incomplete one.** Hydration is NOT a separate optional step appended to ranking for the top few — it is part of what "ranked" means. This step is mandatory and its completion is *gated* at Step 5 (you may not present until it holds).

**Which roles are "survivors" (the set you MUST hydrate):** every role this run scored that is **not discarded** — i.e. `status: ranked`, fit score **≥ 45 (Moderate Fit or above)**, NOT location-FAIL, and NOT blocked by the one-live-application gate. Roles scored Weak (<45) are discarded-in-place (rubric verdict "probably skip"/"skip") and need not be hydrated; expired/location-FAIL/blocked roles are already out. Do **not** silently narrow this to "the top 5" — the whole survivor set gets hydrated, however many that is (it was 107 on the 2026-07-24 run). If the set is large, hydrate in waves under the concurrent-agent cap; do not skip the tail.

*Why this is a hard invariant and not a preference (failure this prevents, 2026-07-25):* a `/rank` run scored 408 postings, persisted 373, presented a shortlist — and hydrated **zero**. Every top role had `detail_dir=NULL`, no `job_posting.md`, no captured form schema. Nothing caught it because hydration was written as an optional post-step and `/apply` "falls back to fetching inline", which *masks* the gap as a slow path instead of *flagging* it as an error. Isaac caught it by eye and correctly said it "shouldn't be up for debate". So it no longer is: Step 5 refuses to run while any survivor is un-hydrated.

Dispatch parallel `general-purpose` agents (~3–6 survivors per agent) via the **Agent tool**, in waves if the survivor set exceeds the concurrent-agent cap. Have each agent **write its result line to disk after every single role** (the same incremental-persistence discipline as Step 2) so an agent death costs one role, not a chunk. Each agent, for its job(s), produces a hydration bundle written under `documents/applications/<company>_<role>/`:

1. **Verbatim posting** → `job_posting.md`. **READ the file Step 2b already wrote — do NOT re-fetch it.** This is the fetch-once rule: the posting was fetched and cached in Step 2b, so hydration reads `documents/applications/<slug>/job_posting.md` from disk. Only fetch from the network if the file is genuinely absent (a role that reached the survivor set without a cached posting — rare, usually a 2b failure), and if you do, write it back to the same path. `/apply` uses this same file as the dossier's job spec and it survives the URL expiring. **Hydrating every shortlisted job here is the point of `/rank`** — a job left un-hydrated (no `detail_dir`, no `job_posting.md`) forces `/apply` onto the slow cold path, which is exactly the latency this stage exists to remove. So Step 4.5 adds only what 2b did NOT already produce: the **form schema**, **employer/apply-route resolution**, and the **company brief** — the posting text itself is reused, never re-downloaded.
2. **Form schema** (the baked ATS query — Ashby `non-user-graphql ApiJobPosting { applicationForm { sections { fieldEntries { field } } } }`; Greenhouse/Lever/Workable equivalents). Capture: `cover_letter_required` (bool), `questions` (list of free-text question titles), `fields` (list of `{title, type, required}`).
3. **Salary benchmark** — `python salary_lookup.py "<Company>" --city "<City>" --json` if the tool is configured; else null.
4. **Company brief** — a tight paragraph the `/apply` reviewer will consume instead of re-researching: mission, product, team/stack, culture, and any recent news relevant to the role. Grounded in fetched pages, not invented.
5. **Provisional gate/fit** — carry over the `/rank` score and verdict.

Write these to `hydration.json` in the same folder:

```json
{
  "company": "...", "role": "...", "location": "...",
  "apply_url": "...", "ats": "ashby|greenhouse|lever|...",
  "fetched_at": "YYYY-MM-DD",
  "form_capture": "ok|failed|not-attempted",
  "cover_letter_required": false,
  "questions": ["What excites you about ...?"],
  "fields": [{"title": "LinkedIn", "type": "String", "required": false}, ...],
  "salary": { ... } ,
  "company_brief": "…",
  "provisional_gate": "PASS|STRETCH|FAIL", "provisional_score": 0-100
}
```

**`form_capture` is mandatory, and empty is not the same as unknown.** The single most damaging hydration bug is writing a *failed* form fetch as an *empty* form, because `questions: []` then reads downstream as the settled fact "this role has no questions" and `/apply` ships a CV-only application into a form that actually asks things. Never emit `[]` to mean "I could not read it".
- Form schema read successfully → `"form_capture": "ok"`, with whatever it genuinely contains (a real empty list is fine here, and only here).
- Fetch failed, errored, returned nothing parseable, or the ATS renders its form client-side → `"form_capture": "failed"`, and set `questions` and `fields` to `null`, not `[]`. Same for `cover_letter_required`: `null`, never `false`.
- Non-ATS source with no form to read (LinkedIn/recruiter routes) → `"form_capture": "not-attempted"` — **but only after the aggregator-resolution step below has been tried and failed.** Reaching `not-attempted` without attempting resolution is itself a defect.

**Aggregators are not the application route — resolve them to the real ATS before giving up.** LinkedIn, Adzuna, Indeed, Otta and Welcome-to-the-Jungle are *listings*, not application forms. The hiring company almost always runs a real ATS board behind them, and that board holds the questions. Treating the aggregator URL as "no form exists" is the single biggest cause of a missed application question, because it fails silently and looks identical to a role that genuinely has no form. For every shortlisted job whose source is an aggregator, attempt in this order and stop at the first hit:
1. **Follow the listing's own apply link.** LinkedIn's "Apply on company website", Adzuna's redirect, Otta's outbound link. These usually land directly on the ATS posting; take its URL and query that ATS's public JSON as normal.
2. **Search the known ATS boards by company slug** before concluding anything: `job-boards.greenhouse.io/<slug>` and `boards-api.greenhouse.io/v1/boards/<slug>/jobs`, `api.lever.co/v0/postings/<slug>?mode=json`, `api.ashbyhq.com/posting-api/job-board/<slug>`, `apply.workable.com/api/v1/widget/accounts/<slug>`. Try the obvious slug variants (`carbonchain`, `carbon-chain`, `octoenergy`). Match the role by title.
3. **Only if all of that misses** is the role genuinely aggregator-only (true for most recruitment-agency listings, where the route really is an email or a LinkedIn Easy Apply). Then write `not-attempted` and add `"apply_route_unknown": true` so `/apply` and `/apply-batch` surface it to Isaac as a pre-submit check rather than silently drafting CV-only.

When resolution succeeds, **record the resolved ATS URL as `apply_url`** and mark the aggregator link as `listing_url`. The resolved URL is the one that goes in the dossier; Isaac applies there, not on LinkedIn.

**Resolve the EMPLOYER, not just the listing, on every agency posting.** A recruitment-agency listing names the agency in `company`; the actual employer is the **end client**, and every downstream rule (the one-live-application gate, batch dedupe, company research, the thin-spec cap, the direct-route rule) needs the client, not the agency. At hydration time:
- Run `effective_employer(company, title)` from `tools/jobs.py` (registry: `job_scraper/agencies.json`) and record the result as `employer` in `hydration.json`, alongside `agency: "<agency name>"` when the listing is agency-sourced.
- If the title does not disclose the client, **look for it in the body** — "our client", "we are working with", a product description, a named consultant. Store what you find.
- Still undisclosed → `"employer_unknown": true`. That is a **thin spec (cap 75)**, because the company cannot be researched or verified, and it means the role is never blocked by the one-live-application gate (no employer, no provable collision).
- **When you do identify the client, check their own board** (`greenhouse.io/<slug>`, `api.lever.co/v0/postings/<slug>`, Ashby, their careers page) and record the direct posting as `apply_url`, demoting the agency link to `listing_url`.
- **Add any newly-identified agency to `job_scraper/agencies.json`.** It is a data file so this costs nothing, and an unregistered agency silently blocks its own other roles.

Full rule: `04-job-evaluation.md` § Agencies.

**Standing policy: apply DIRECT whenever a direct route exists.** Isaac's rule, stated 2026-07-22: "always direct when we can." Where a role is advertised by a recruitment agency but the hiring company also has its own board, careers page or YC/Work-at-a-Startup listing, **the direct route is the one to record and recommend**, and the agency listing becomes `listing_url`. Direct applications avoid the agency fee that makes a candidate more expensive than an equivalent direct applicant, and avoid the conflict that arises when the same person is submitted through two channels. Surface the choice explicitly when both routes exist rather than silently picking one. (This does not mean avoiding agencies — Isaac is happy to apply through the same recruiter repeatedly, and an agency-only listing is applied to normally.)

*Failure this prevents (2026-07-21/22).* A five-role batch hydrated three LinkedIn roles and one Adzuna role straight to `not-attempted`. Both roles that a downstream agent bothered to resolve turned out to have live boards with required questions hydration had reported as absent: **Carbon Chain** was on Greenhouse (`carbonchain/5786296004`) with an optional cover letter and a required 300-word Situation/Action/Impact question — the hydration note actively asserted the role was *not* on the board, which was false — and **Octopus** was on Lever with four required fields including salary expectation. That is a 2-of-2 miss rate on the ones anyone checked, and the other three shipped with the route still unknown. Isaac's reaction: "we really need to be capturing this stuff in advance."

**THE ATS API IS NOT THE SOURCE OF TRUTH FOR QUESTION TEXT. It returns the label only.** Verified against Greenhouse 2026-07-22: `boards-api.greenhouse.io/v1/boards/carbonchain/jobs/5786296004?questions=true` returns exactly 127 characters for the free-text question, *"Can you provide an example of a time when you saw an opportunity to push for a more ambitious solution to an important problem."* — and **nothing else**. No word limit, no requested structure, no framing paragraph, no link. All of that lives only in the **rendered application page**. Assume the same of Lever, Ashby and Workable unless proven otherwise.

**Therefore: for any role whose form has one or more free-text questions, the rendered `/application` page MUST be read, not just the API.** Use the browser (Claude in Chrome) at rank time where possible, and record `questions_source: "rendered-form" | "api-label-only"` in the hydration record so `/apply` knows whether it is working from the real brief or a stub. `api-label-only` is a WARNING state, not a complete capture, and `/apply` must resolve it before drafting.

**Dangling-reference check (mechanical, catches truncation without needing the source).** Scan every captured question for a reference to something that is not present in the captured text: *"can be found here"*, *"see below"*, *"as described above"*, *"our values"*, *"the link"*, *"our principles"*, *"see the attached"*. **A reference with no referent is proof the capture is incomplete.** Do not record it as complete; go and get the rest. This one check would have caught the CarbonChain failure instantly, because the stored text said "our company values can be found here" while storing no values and no link.

**Capture the question's FULL text and its surrounding context, not just the interrogative sentence.** A form question is frequently wrapped in instructions that change what a good answer looks like, and a capture that grabs only the sentence ending in a question mark silently drops the actual brief. Record verbatim: the question, any word or character limit, any requested structure, **any framing paragraph before or after it**, and **the destination of any link inside it** (follow the link and store what it says, or at minimum store the URL so `/apply` can). Store the whole thing in `questions[]`, not a tidied summary.

*Failure this prevents (2026-07-22, CarbonChain).* The captured question was *"Can you provide an example of a time when you saw an opportunity to push for a more ambitious solution to an important problem? (fewer than 300 words, Situation / Action / Impact)"*. The real question on the form continued: *"Throughout the interview process we are looking to collect recent examples of when you have demonstrated our company values. Our company values can be found here [link]"*, and the requested **Action** section reads *"the action you took **and how this action demonstrates one of our company values**."* An answer was drafted, reviewed three times and put in a dossier without naming a single company value, because the requirement was never captured. Isaac spotted it himself. The values were on the company's own `/interview-process` page and took one fetch to find.

**When a posting or form references company values, culture principles or leadership principles, go and read them and store them** in the hydration record. They are usually on a `/values`, `/culture`, `/about` or `/interview-process` page. They shape both form answers and interview prep, and "the link was there but nobody followed it" is not an acceptable reason to have missed them.

**Sanity invariant — an ATS form with zero fields is impossible.** Every Ashby/Greenhouse/Lever/Workable application form has at least name, email and resume. So for any job where `ats` is a real ATS, `fields: []` is proof the capture failed, never a description of the form. Assert this before writing the file: if `ats != linkedin/recruiter` and `fields` is empty, you did not read the form — write `"form_capture": "failed"` with nulls. Do not record the empty result.

**The working Ashby form query (verified 2026-07-21).** Ashby's public GraphQL changed shape, and the stale query is what produced the Multiverse failure. `FormRender.formDefinition` and `sectionsAndFields` no longer exist; introspection is disabled, so a wrong field name just errors and looks like "no form". The shape that works:

```
POST https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting
query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) {
  jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) {
    applicationForm { sections { fieldEntries { field isRequired } } }
  }
}
```

**`field` is a JSON scalar and must be requested BARE** (`fieldEntries { field isRequired }`). Adding a subselection on it — `field { title type }` — is a GraphQL error, and the error path returns nothing, which is indistinguishable from "this form has no questions". That single detail cost two separate agents a failed capture on 2026-07-21/22; once corrected, every Ashby role returned a real 6-13 field schema.

Note the posting text and the form come from **different endpoints** (`api.ashbyhq.com/posting-api/job-board/<board>` for `descriptionPlain`, the GraphQL above for the form). They fail independently, so a successful posting fetch says nothing about the form. If the GraphQL errors or returns empty, that is `form_capture: "failed"` with nulls, never an empty form. Other useful routes found the same day: WeWorkRemotely posting text lives in `div.lis-container__job__content__description` (a naive extract grabs the related-jobs sidebar instead); WWR/RemoteOK 403 under WebFetch but work over curl with a browser UA; Welcome-to-the-Jungle 403s bots, so fetch the company's Ashby board directly; Adzuna `/land/ad/<id>` 403s where `/jobs/details/<id>` works. Adzuna also publishes *estimated* salaries — record those as `null`, never as stated comp.

**Client-side-rendered forms are the known failure mode.** Some Ashby boards return the posting fine over REST while the application form is rendered in the browser, so a plain fetch of the `/application` URL contains none of the questions. Getting `descriptionPlain` back is NOT evidence the form was captured; the two come from different endpoints and fail independently. Verify the form separately, and mark it `failed` when the GraphQL query comes back empty rather than assuming the form is bare.

**Failure this prevents (2026-07-21, Multiverse).** Hydration wrote `cover_letter_required: false, questions: [], fields: []` for an Ashby role whose live form has an optional cover-letter upload, a "Why Multiverse?" free-text question, and eight other fields including a Paddington-office commitment and notice period. Edra, hydrated in the same run against the same ATS, captured `1 question / 10 fields` correctly, so the tooling was working; Multiverse simply failed and said nothing. `/apply-batch` then correctly trusted the record and shipped a CV-only application, missing the question entirely. The zero-fields invariant above would have caught it instantly.

When a job is hydrated, set its `detail_dir` in `job_scraper/jobs.json` to the folder path (`documents/applications/<company>_<role>/`). That pointer is how every downstream tool finds the heavy nested data (verbatim posting, requirements, form schema, company brief) without the list itself ever having to inline it — the list stays a lean, readable index; the folder holds the detail.

Hydration *content* is best-effort per role: if a job's ATS has no queryable schema or a fetch is bot-walled, record what you got, mark `form_capture`/`posting_capture` honestly (empty ≠ unknown), and note the gap — `/apply` falls back to fetching inline for that specific missing field. **But "attempted and partially failed" is NOT the same as "not attempted".** Every survivor MUST have a folder, a `hydration.json`, and a `detail_dir` set, even when some field inside came back blocked. A bot-walled posting is a hydrated role with `posting_capture: "blocked"`; a role with no folder at all is an un-hydrated survivor, which is the defect this step exists to prevent.

## Step 5: Present the Shortlist

**GATE (blocking, runs before you present anything).** Verify the Step 4.5 invariant actually holds: **no survivor may reach this step with `detail_dir` unset.** Check it mechanically — e.g. `python tools/jobs.py hydration-audit` (or a direct DB query) for every `status='ranked'` row with `rank_score >= 45` that is not blocked/location-FAIL and confirm each has a non-null `detail_dir` pointing at a folder that contains `hydration.json`. If any survivor is un-hydrated, **go back to Step 4.5 and hydrate the missing ones (re-dispatch agents for exactly those job_ids) before presenting.** Do not present a shortlist while the invariant is violated, and do not quietly downgrade the requirement to "the top few". Report the audit result in the summary (e.g. "hydration: 107/107 survivors hydrated, 9 with bot-walled postings recorded").

```
## Job Ranking - YYYY-MM-DD

Ranked <N> new postings (<X> shortlisted, <Y> below threshold, <Z> expired/vetoed).

### Shortlist

| # | Score | Verdict | Title | Company | Location | Deadline | |
|---|-------|---------|-------|---------|----------|----------|---|
| 1 | 78 | Strong Fit | ... | ... | ... | ... | 🔥 |

### Why these ranked highest
**1. <Title> at <Company> (78)** - [2-3 strength bullets and the honest gap, from the agent's findings]
[repeat for each shortlisted job]

### Below threshold
| Score | Verdict | Title | Company | One-line reason |

### Excluded
- <Title> at <Company> - location FAIL: requires relocation
- <Title> at <Company> - expired <date>
```

Rules for the presentation:

- Every claim traces to fetched posting text or the profile - no invented details.
- Say explicitly that these are **triage scores from the posting text only**, and that `/apply` will re-evaluate with company research before anything is drafted.
- Then ask: "Want to apply to any of these? Give me the number(s) and I'll start with the full `/apply` workflow."
- If the user picks one, run the `/apply` workflow on that job's URL. Its **hydration record** (`documents/applications/<company>_<role>/hydration.json` + `job_posting.md`, written in Step 4.5) is ready, so `/apply` skips the fetching and starts fast: it does a liveness ping, confirms the provisional evaluation, and goes straight to drafting. `/apply` still owns the final decision to draft.

---

## Important Rules

1. **Never rank unfetched postings.** A job whose posting cannot be retrieved is marked expired, not guessed at.
2. **Triage depth only.** No company research, no salary lookups, no reviewer agents - `/rank` exists to be cheap enough to run on every scrape batch.
3. **Deal-breakers veto scores.** A 90-point job that fails a location deal-breaker is excluded, not ranked first.
4. **Honest scoring.** Gaps are reported per job; a low-scoring posting is presented as such. The score bands and weights come from `04-job-evaluation.md` - if the user disagrees with a ranking, the fix is updating their profile or the framework, not bending scores.
5. **State stays consistent.** `jobs.json` fields are only added to an entry, never removed, so `/scrape`'s dedup keeps working; the tracker is read-only for this command.
6. **The shortlist is kept fresh, not just built.** Step 1.5 re-verifies liveness of stale ranked jobs on every run and expires the dead ones, so the top of the list is always applyable. A stale-but-live job has its `rank_date` bumped so it is not re-swept daily. Never let `/apply` be the first thing to discover a posting died days ago — that is this command's job to catch.
