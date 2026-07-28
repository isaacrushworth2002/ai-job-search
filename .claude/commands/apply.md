# /apply - Drafter-Reviewer Job Application Workflow

You are orchestrating a two-agent job application workflow. The job posting is provided below as `$ARGUMENTS` (either a URL or pasted text).

Follow these steps **exactly in order**. Do not skip steps.

**Token-efficiency rules for this workflow:**
- Never re-Read a file whose contents are already in your context from an earlier step. If you read it in Step 1, it is still available in Step 2.
- When dispatching the reviewer agent, pass draft content **inline in the agent prompt** rather than asking the agent to Read files you already have in memory.
- Run the full verification checklist exactly once, at the end (Step 6). The reviewer focuses on content critique, not verification.
- Step 5 (compile and inspect PDFs) is mandatory and non-skippable — LaTeX page-break decisions are unpredictable, and `.tex` files that look fine often produce broken PDFs (orphaned entry titles, cover letters spilling to page 2, bullet fonts mismatching).

---

## Step 0: Parse Input (use the hydration record if one exists — `/apply` must be FAST)

**Release sub-command:** if `$ARGUMENTS` begins with `release` (e.g. `/apply release Octopus`, or `/apply release all`), this is a claim-clearing request, not a drafting request. Run `python tools/jobs.py release --company "<name>"` (or `--all`), report the released count, and stop. This returns a stranded claim from a crashed or abandoned run to the pool (claims are hold-until-cleared, so nothing re-opens them automatically).

**If `$ARGUMENTS` is not a specific posting** (empty, or a request like "pick a mid-tier job" / "apply to the top one"), do NOT go hunting for a list — the single canonical list is `job_scraper/jobs.json`, a JSON array already sorted by `rank_score` descending, one job per line. Read the top of it (or grep for the band you want) and pick from there: `strong` ≥70, `good` 60–69, `mid` 50–59, `weak` <50, excluding anything whose company is already in `job_search_tracker.csv`. That selection is a few seconds, not a research task. Then take the chosen entry's `url` and continue Step 0 as normal.


The slow, network-bound work (fetching the posting, reading the form schema, salary, company research) belongs to the **ingestion stage** (`/rank` hydrates shortlisted jobs), not here. `/apply` should start from pre-collected data and spend its time on drafting and review, not fetching. So:

1. **Look for a hydration record.** If `$ARGUMENTS` matches a job already hydrated by `/rank`, its data is at `documents/applications/<company>_<role>/hydration.json` (verbatim posting saved alongside as `job_posting.md`, plus form schema, salary, company brief, provisional gate/fit). Match by URL first, then by company+role. If found, **load it and skip the fetching** — you already have the posting, the form schema, the company brief, and a provisional score.

   **But verify the form schema before trusting it.** A hydration record can carry a good posting and a broken form capture; the two come from different endpoints and fail independently, so `job_posting.md` being present proves nothing about the form. Trust `questions`/`fields`/`cover_letter_required` only when `form_capture == "ok"`. If it is `"failed"`, `"not-attempted"`, absent, or the values are `null` — **or if `fields` is empty on a real ATS, which is impossible since every ATS form has at least name/email/resume** — the form is UNKNOWN. Re-query the ATS (Ashby: `non-user-graphql ApiJobPosting { applicationForm { sections { fieldEntries { field } } } }`), and if that comes back empty too, open the live `/application` URL in the browser and read the form. "CV-only" is a fact you confirm, never a default you fall into by finding nothing. (Multiverse, 2026-07-21: hydration recorded no questions and no cover letter; the live form had an optional cover-letter upload and a "Why Multiverse?" question, and a bare CV went out.)
   - **Liveness gate (cheap but ROBUST — a rendering page is NOT proof of life).** This is the last thing standing between a rotted shortlist entry and wasted drafting effort, so do not treat "the description loaded" as "the job is open." Many boards keep serving the full posting after applications close, and asking a WebFetch "is this live?" gets a false yes. Check for a **positive open signal** and a **positive dead signal**, and stop on the dead one:
     - **LinkedIn** (`linkedin.com/jobs/view/...`): **a logged-out `WebFetch` CANNOT read LinkedIn liveness — it only ever sees the login wall, so its "I found no 'no longer accepting' text" is meaningless and must NEVER be treated as a live signal.** (This exact false-live cost a drafting run: WebFetch reported "no dead signal" on a posting that was actually closed.) LinkedIn liveness MUST be read from the **logged-in** page via **Claude in Chrome**: load the job-view URL and look for a live **Apply / Easy Apply button** (= open) versus **"No longer accepting applications"** / a greyed-or-absent Apply button / "This job is no longer available" / a redirect to `/jobs/search` (= expired). If several Chrome browsers are connected, ask the user which has their LinkedIn session (per the Claude-in-Chrome selection rule); do not guess.
       - **Job-ID churn / repost trap (mandatory — this is the second half of the bug).** LinkedIn job IDs are ephemeral, and recruiter-fed postings ("at <agency>") routinely **repost the same role under a NEW job ID** when the old one expires. So a dead *pinned* URL does NOT mean the role is dead — the pinned ID going stale is expected. Before declaring a LinkedIn role expired, **search for a live repost in Chrome**: navigate to `https://www.linkedin.com/jobs/search/?keywords=<Company>%20<Role>&location=United%20Kingdom` and read the results. If a matching posting is live (fresh "posted N ago", live Apply button, same company+role), it is a repost under a new ID — **adopt it**: update that entry's `url` AND `key` in `job_scraper/jobs.json`, update `apply_url` in the hydration record, and draft against the live URL. Only when the pinned posting is dead AND no live repost is found is the role genuinely expired.
     - **ATS pages** (Ashby/Greenhouse/Lever/Workable): re-hit the public JSON endpoint from the recipe below; if the job `id` is absent from the board feed, or the endpoint 404s, it is expired even if a cached HTML page still renders.
     - **Any board:** a 404, a redirect to a listing/search page, or "no longer available/position filled/closed" text = expired.
     - **Verdict:** on a positive dead signal (and, for LinkedIn, no live repost found), tell the user the posting has expired and stop (do not draft against a dead posting). On a positive open signal, proceed. If the result is **ambiguous** (page renders but no open/closed signal, or the fetch is unreachable), do NOT silently proceed — tell the user "I can't confirm this posting is still open (checked X, saw Y); want me to draft anyway or skip?" and let them decide. **For LinkedIn specifically, "ambiguous" includes "Claude in Chrome is not connected or has no logged-in LinkedIn session"** — in that case ask the user to confirm liveness in their own browser (and to paste the live URL if the role has reposted under a new ID); NEVER fall back to a logged-out `WebFetch` verdict, which cannot see the apply state. A false "live" that wastes a full drafting run is the exact failure this gate exists to prevent.
2. **No hydration record (cold URL or pasted text)** — fall back to fetching inline. Use the **known-good per-ATS recipe** below so the cold path is one reliable pass, never trial-and-error (a wrong GraphQL field or a JS-only page costs a wasted round-trip):
   - **Ashby** (`jobs.ashbyhq.com/<board>/<id>`): the posting **text** and the **form schema** come from two different endpoints — do NOT try to get both from one GraphQL query (`descriptionPlain` is NOT a field on the GraphQL type; querying it errors and wastes a call). Get the **text** from the public REST posting-api: `curl -s "https://api.ashbyhq.com/posting-api/job-board/<board>?includeCompensation=true"`, then pick the job whose **`id`** field equals `<id>` (the REST endpoint keys the job on `id` — there is NO `jobPostingId` field here; matching on `jobPostingId` finds nothing and wastes a re-fetch) and read its `descriptionPlain`, `location`, `workplaceType`, and `compensation`. Get the **form schema** from the baked GraphQL query in Step 2 (that GraphQL variable IS called `jobPostingId` — same `<id>` value, different field name; don't conflate the two endpoints). Fire BOTH curls in ONE Bash call (they are independent) so it is a single round-trip, not two.
   - **Greenhouse** (`boards-api.greenhouse.io/v1/boards/<board>/jobs/<id>?questions=true`), **Lever**, **Workable**: their public JSON endpoints return description + questions together.
   - **Unknown / JS-only ATS**: only then `WebFetch` the posting URL (or load the live page via Claude in Chrome).
   You will also need the form-schema check (Step 2) and a light company-research pass (Step 3 feeds the reviewer) that a hydrated job would already have.
3. Extract / confirm: **company name**, **role title**, **department**, **location**, **language** (Danish or English), and note whether you are working from a hydration record or a cold fetch.
4. **Resolve the canonical application folder — do NOT freehand `<company>_<role>`.** `/rank` already created the per-role folder and recorded its path in the matching `job_scraper/jobs.json` entry's **`detail_dir`** field (e.g. `documents/applications/octopus-energy_senior-ai-engineer/`). That path is authoritative: **use `detail_dir` verbatim** for every file this workflow writes (`job_posting.md`, `form_answers.md`, `form_fields.json`, `dossier.html`) and read the hydration record from it. Deriving your own slug is the bug that mints a duplicate folder alongside the hydrated one (`octopus_senior-ai-engineer` next to `octopus-energy_senior-ai-engineer`). Only when there is **no** matching jobs.json entry (a genuinely cold URL) do you derive `<company>_<role>` yourself — and then use that same derived path consistently for all files. Everywhere below that shows `documents/applications/<company>_<role>/`, substitute the resolved `detail_dir`.

---

## Step 0.5: CLAIM the role (MANDATORY, before any drafting — this is what makes parallel runs safe)

The single most disruptive scaling bug is two concurrent conversations (or two `/apply-batch` runs) drafting the **same** role, because a job stays `status: ranked` from selection all the way until the user submits and runs `/outcome`. Nothing marks that a role is *being worked*. The claim closes that window.

**The moment a specific role is chosen — before Step 1 — claim it through the CLI:**

```bash
python tools/jobs.py claim <job_id> --by "apply <company> <YYYY-MM-DD>"   # e.g. J0926
```

This is a single conditional `UPDATE ... WHERE status='ranked'` inside SQLite, so it is genuinely atomic: **exactly one caller can ever win a role**, no matter how many conversations race for it. It sets `status='drafting'`.
- **Exit 0** and `{"claimed": true, ...}` → the role is yours. It returns `detail_dir` too, so you have the folder in the same call. Proceed.
- **Exit 1** and `{"claimed": false, "reason": "already drafting by ..."}` → another run got there first. **Yield it and pick the next role.** Never override someone else's claim.

Do NOT hand-edit `job_scraper/jobs.json` to claim. That file is now a **derived export**, not the source of truth (see below); editing it changes nothing and will be overwritten.

**Selection everywhere excludes claimed roles.** A candidate is only `status == ranked` (plus the gate/location filters). `drafting`, `drafted`, `applied`, `skipped`, `rejected`, `expired`, `parked` are all off the table. So once claimed, a role is invisible to every other run.

**`drafting` is not `drafted`.** The claim marks the role as *being worked on*. It is promoted to `drafted` only at the very end of this command, once every artifact exists and the verification checklist has passed (Step 9). Never set `drafted` early — the whole value of the split is that a run which dies halfway stays visibly at `drafting` instead of appearing in Isaac's review queue as finished work.

**Claims are held until cleared manually (no auto-expiry).** A claim resolves one of two ways: `/outcome` on submit moves it `drafted → applied`, or the user explicitly releases it with `python tools/jobs.py release --company "<X>"` (or `--all`, or `--drafting-only` to reclaim just the abandoned runs). If a run is abandoned (PC off, crash), its claim **persists** — the role will not silently re-open. Never auto-revert a claim on a timer; the user chose hold-until-cleared precisely so a crashed run never hands the same role to the next batch by surprise.

**State lives in `job_scraper/jobs.db` (SQLite), reached only through `tools/jobs.py`.** It is the single source of truth for job state. `job_scraper/jobs.json` and `job_search_tracker.csv` are **derived exports** regenerated by `python tools/jobs.py export --csv job_search_tracker.csv` — read them freely for grepping, but never write them; a hand-edit is silently discarded on the next export. Useful commands: `stats`, `get <key>`, `select --top N [--gated]`, `set-status <key> <status>`, `rank-set`, `applied`.

**If `$ARGUMENTS` is a cold URL with no jobs.json entry,** there is nothing to claim (it is not in the shared list); proceed, and the tracker row written at `/outcome` is the dedup record.

---

## Step 1: DRAFTER - Evaluate Fit

Read the evaluation framework:
- `.claude/skills/job-application-assistant/04-job-evaluation.md`
- `.claude/skills/job-application-assistant/01-candidate-profile.md`

Using the framework from `04-job-evaluation.md`, evaluate the job posting against the candidate's profile. **If you loaded a hydration record, it already contains the salary benchmark, company brief, and a provisional gate/fit score — use them; do not re-run the lookup or re-research.** Confirm the provisional evaluation still holds (a quick sanity check, not a fresh evaluation) and move on.

Only if there is NO hydrated salary and the salary lookup tool is configured, run:

```bash
python salary_lookup.py "<Company Name>" --json
```

If the posting specifies a city, add `--city "<City>"` to narrow results. Parse the JSON output and include the salary benchmark in the evaluation. If the tool is not configured or returns an error, skip the salary benchmark.

### Extract the requirement checklist (MANDATORY - this is the spine of the whole workflow)

Before evaluating, extract from the posting a **complete, explicit requirement checklist**: every REQUIRED skill/quality, every BONUS/nice-to-have, and any "must show" ask (portfolio artifacts, GitHub, links). Write it out as a list. Everything downstream (drafting, review, the dossier) is measured against this list. A CV that does not visibly hit every required item gets rejected, so the list is not optional colour, it is the target.

Then present a brief evaluation: skills match, experience match, behavioural/culture fit, salary benchmark (if the tool is configured), and an overall fit verdict against the gate model in `04-job-evaluation.md`.

**Proceed by default.** If the role clears the hireability gate (PASS or STRETCH), continue straight to Step 2 without pausing, this is a one-shot workflow that produces a finished, reviewable package. Only stop to ask the user if the role is a gate FAIL / weak fit (not worth the effort) or there is a genuine judgement call the user must make. Do not pause for routine "should I proceed?" approval.

**A stored gate is never a substitute for evaluating the gate here.** `hydration.json`'s `provisional_gate` and `jobs.json`'s `rank_verdict` are *inputs*, not verdicts: both may come from a rank pass that never gated anything. A blank `rank_verdict`, or a bare fit phrase like `"Strong Fit"` carrying no `[gate ...]` tag, means UNGATED, not PASS — absence of a FAIL tag is not evidence of a pass. Always run the gate model in `04-job-evaluation.md` against the requirement checklist you just extracted, and let that decide. If your fresh evaluation contradicts the stored score (common for roles ranked before the current rubric), **trust your evaluation** and say so in the run report so the stale entry gets corrected.

**Weigh gaps by where they sit, not by how many there are.** A settled hard gap on an *emphasised or required* requirement, above all one that is the role's defining competency, is close to disqualifying and must outweigh broad stack overlap elsewhere. This is the specific miscalibration that put roles in the mid-80s whose #1 required qualification was something the profile marks a firm zero (agentic AI, RAG, evals, MCP, deep AWS, real Postgres). Count *which* requirement is missing before counting how many.

---

## Step 2: DRAFTER - Draft CV + Cover Letter

You already have `01-candidate-profile.md` and `04-job-evaluation.md` in context from Step 1. **Do not re-read them.**

Read only the reference files you do not yet have:
- `.claude/skills/job-application-assistant/03-writing-style.md`
- `.claude/skills/job-application-assistant/05-cv-templates.md`
- `.claude/skills/job-application-assistant/06-cover-letter-templates.md`

For LaTeX/structural reference use ONLY the master and the template doc — never a previous tailored CV:
- `cv/main_example.tex` (the master) for the preamble, section macros, and `\cventry` structure
- `05-cv-templates.md` for the canonical contact block, geometry, and spacing
- For a cover letter (only if required), `cover_letters/cover_*.tex` / `Cover_*.tex` as a template reference

**NEVER build a CV from a previous tailored CV (`cv/main_<othercompany>.tex`).** Copying a prior tailored CV anchors you to what already exists and quietly smuggles the last role's content/emphasis into this one — you end up editing an existing CV instead of building from THIS job spec. Take only the LaTeX *scaffolding* from the master, then select and word every content slot fresh from `01-candidate-profile.md` against this posting's requirement checklist. The spec drives the CV; the master profile is the source of facts; a peer CV is off-limits as a base.

### CV (`cv/main_<company>.tex`) - draft it REQUIREMENT BY REQUIREMENT

The CV is not "tell the candidate's story"; it is "visibly satisfy the posting's checklist." Work through the requirement checklist from Step 1 one item at a time:

- **For EACH required item and each bonus, put the candidate's strongest REAL evidence on the CV** so a hiring manager skimming for 30 seconds clearly sees it hit. Prefer concrete experience bullets over abstract profile claims.
- **Mine `01-candidate-profile.md` hard. Under-selling is a failure, not just over-selling.** If the profile documents a skill the posting asks for, it MUST appear on the CV, never leave documented experience sitting as a "gap" (this is the single most common failure: e.g. marking "design" a gap when the candidate designed the whole frontend).
- **Only genuine gaps stay gaps.** If the candidate truly lacks a required item, acknowledge it honestly and never keyword-stuff. But confirm it is a real gap by checking the profile first, not an oversight.
- Apply the stage-based positioning and stat discipline from `03-writing-style.md` (anchor every multiplier; founder-led vs big-firm framing).
- **If the posting asks for a portfolio artifact / GitHub / "show hard problems solved":** see `.claude/skills/job-application-assistant/08-portfolio-artifacts.md` for what to link and how (a hosted write-up link on the hard-problem bullet, or "available on request" as an honest interim). Never claim an artifact that does not exist.
- Always in **English**; follow the moderncv/banking format from `05-cv-templates.md`; keep to **exactly 1 page**.
- **Draft to the page's budget on the FIRST pass — do not draft-then-binary-search via recompiles.** After writing the `.tex`, run `python tools/cv_line_budget.py cv/main_<company>.tex`: it predicts the rendered length from the source (no compile) and reports IN BAND / OVER by ~N rows / UNDER by ~N rows against the ~51-row full page (default target ~47, a deliberate 4-row safety margin under the page so an under-estimate never spills to a second page). **Edit until it reads IN BAND before you compile once.** The standard template (Times New Roman 11pt, `hscale=0.87,vscale=0.90`) holds ~51 text rows (~128 chars per full-width row) after the airier-spacing change; the tool default of 47 already bakes in the margin, so just run it bare and get to IN BAND. This is the single biggest time saver: the recompile-measure-edit loop is the slowest part of `/apply`, and it exists only because CVs get drafted to an unknown length — the estimator removes that. **When it says OVER/UNDER by ~N rows, fix it in WHOLE ROWS (drop/add N bullets, or make a described entry title-only). NEVER shave a few words to drop a row — a sub-row trim re-wraps to the same row count and wastes a compile** (this exact anti-pattern caused a 10-compile loop). The estimate runs ~3 rows conservative, so "IN BAND at the low edge" is sized right; it is ±2-3 rows, so Step 5b's compiled gate still confirms, but you reach it in 1-2 compiles, not 10.
- **Obey the slot model (`05-cv-templates.md` → "The slot model").** Every line is one slot; each must be (1) true, (2) the strongest available evidence for a spec requirement, and (3) a *new fact* about the candidate, not a restatement of another slot. Stacking multiple distinct slots on one heavily-weighted requirement is good; the same fact in two slots is a defect. On a single-employer CV, Core Competencies must be **strictly additive** to the experience bullets (skills/tools not already stated there) or dropped — never a paraphrase of what the bullets say.
- **Take the LaTeX scaffolding from the master (`cv/main_example.tex`), never from a peer tailored CV** (see the sources note above). Use the canonical visible-URL contact block from `05-cv-templates.md` (a previous CV shipped with an ATS-invisible `\href{url}{LinkedIn}` label). Do NOT wrap `\cventry` in an `itemize` (see `05` "Structural rule").
- **Pick section headings only from the closed set in `05` "Allowed sections". Do not invent narrow one-off sections.** Paid jobs go under `Professional Experience`. Everything that is NOT a paid job but earns a slot — club/leadership roles, volunteering, independent/side projects — pools into the broad `Other Experience` catch-all, never its own narrow heading (`Leadership`, `Activities`, and a one-item `Independent Projects` are the trap). The ≥2-items rule applies to every section: `Other Experience` exists so a lone club role and a lone side project combine into one legitimate 2-item section instead of two tinpot ones. If even `Other Experience` would hold only one item, drop that item.
- **Build a fill backlog while drafting (do this up front, it makes filling mechanical).** As you draft, keep a ranked list of 4-6 EXTRA real slots that target this posting's requirements but did not make the first cut — more experience bullets, a genuinely relevant older role (e.g. a leadership/ownership role), a relevant side project, an award line. Mine `01-candidate-profile.md` for these; each must still pass the slot model (true, requirement-targeted, a new fact). **Each backlog item MUST carry its correct placement** — the exact section and `.tex` form it will take when pulled (a leadership role → its own `\cventry` under a correctly-named section, an award → an `Awards` section, a side project → `Independent Projects`). NEVER append fill content onto an unrelated line (e.g. an award onto the degree description — that miscategorisation has shipped before). The page-fill loop in Step 5b pulls from this backlog by measured need, so "the page is short" is never a moment of invention — it is "add backlog item 1 into its stated section, recompile, re-measure." A CV that under-fills because the drafter ran out of ideas is a preparation failure: the candidate's profile is deep, there is always another relevant slot.
- **Include 1-2 SHORT one-line slots in the backlog for fine fill.** Full 2-line bullets make the fill loop oscillate (one line short ↔ one line over / 2 pages) because they can't land the last line precisely. Keep a couple of genuinely-relevant one-line items (a tight one-line bullet, or a bullet you can expand by a phrase) specifically to close the final gap to the bottom margin. The gate passes when content ends within ~1 line of the bottom margin (one line from overflow), and one-line slots are how you land there without oscillating.
- **The backlog is reviewed WITH the draft (this closes a real hole).** Content pulled in during the Step 5 fill loop used to bypass the content reviewer entirely — which is how a miscategorised section and a mis-placed award shipped. So pass the full backlog to the reviewer in Step 3 (it audits each backlog item's slot-quality AND its stated placement), and only pull PRE-VETTED backlog items during the fill loop. Any fill content not vetted in Step 3 does not go on the CV.

Before moving on, run the **slot self-check**: walk every line and, for each, name the spec requirement it serves and confirm no earlier line already states the same fact. Any line that serves no requirement, or repeats a fact, is replaced with the best unused evidence for the least-covered requirement (never left as filler). Then the coverage check: for each requirement, is it now visibly on the CV (covered / partial / honest-gap)? If any required item is not covered and the profile supports it, fix the draft before proceeding.

**PLAUSIBLE-SKILL PROBE (MANDATORY — do NOT silently draft the thin version).** The profile is not complete; it is what has been mined so far. So for every spec requirement that is **emphasised or required** but comes out **MISSING, PARTIAL, or only thinly covered** from the profile, ask before you finalise: *is this plausibly something Isaac has that just isn't documented, or is documented only as a mechanism without the headline metric/outcome?* If yes, **STOP and push him** with a short, specific question before drafting the thin version or marking it a gap. **EXCEPTION — check the "SETTLED HARD GAPS" section of `01-candidate-profile.md` FIRST.** Anything listed there (currently: agentic/RAG/evals, real Postgres, AWS/GCP, audio/video processing, ML/matching/recommendation) is a confirmed firm zero — leave it as a visible gap and do NOT probe it. Re-asking a settled gap is its own documented failure. This is a deliberate exception to "proceed by default" — it is a documented standing preference (see the plausible-skill-check guidance in memory), and skipping it is a real failure. The canonical miss: a spec emphasises "reason about cost trade-offs", the profile lists cost *mechanisms* (auto-scaling, cost CI gate) but no headline *number*, and the draft ships the mechanisms without ever asking "you clearly run this lean — is there a metric, e.g. infra as % of revenue?". Batch these probes into one tight set of questions (don't interrogate line by line), ask them, fold his answers in, and — if the answer is a new claimable fact — record it in `01-candidate-profile.md` so future runs inherit it. Only after the probe may a requirement be finalised as a genuine honest gap.

### Read the form schema (cover-letter requirement + questions + fields — ONE call)

If a hydration record exists it already holds the form schema; use it. Otherwise read it now — the same schema drives the cover-letter decision (below), the free-text questions (drafted later this step), and the dossier's Form fields section (Step 5.5), so fetch it once.

**Ashby (baked query — no schema guessing).** The `field` object is a JSON scalar, so select it whole. For board `<board>` (the slug in `jobs.ashbyhq.com/<board>`) and posting `<id>`:

```bash
curl -s "https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting" \
  -H "Content-Type: application/json" -X POST \
  -d '{"operationName":"ApiJobPosting","variables":{"organizationHostedJobsPageName":"<board>","jobPostingId":"<id>"},"query":"query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) { applicationForm { sections { title fieldEntries { field } } } } }"}' \
  | python -c "import sys,json; [print('REQ' if f.get('isRequired') else 'opt', f.get('type'),'|',f.get('title')) for s in json.load(sys.stdin)['data']['jobPosting']['applicationForm']['sections'] for fe in s['fieldEntries'] for f in [fe['field']]]"
```

This prints every field with its type and required flag, including any `LongText` free-text questions and whether a `File`/cover-letter field exists. Greenhouse (`boards-api.greenhouse.io/v1/boards/<board>/jobs/<id>?questions=true`), Lever, and Workable have equivalent public endpoints. If the ATS is unknown or JS-only, load the live `/application` page (Claude in Chrome).

### Cover Letter - VERIFY IT IS REQUIRED BEFORE DRAFTING (default: skip)

**Do not draft a cover letter until the form schema above confirms a cover-letter field exists and is required.** Forms frequently have no cover letter field at all - often custom short-answer questions instead.

## STOP RULE: once an answer meets the bar, stop (MANDATORY, overrides the urge to improve)

**When a draft answers the question, is truthful, and passes the checks, it is DONE. Say so and stop.**

**Do NOT, on a working answer:**
- propose switching to a different example or story
- propose restructuring it
- offer "a stronger angle", "a better fit", or "one more pass"
- reopen a choice that has already been made and works

**Suggesting a better story on a finished answer is not an improvement, it is a restart.** It throws away a reviewed, verified artifact and starts the review cycle from zero. Isaac's words, 2026-07-22: *"restarts are the main thing stopping me submitting."* A marginally better answer that never gets submitted is worth nothing against a good answer that goes out today.

**The only grounds for reopening a finished answer:** it is factually **wrong**, or it **fails to answer the question asked** (including a stated requirement such as naming a company value, a word limit, or a requested structure). "A different example might be marginally better" is not grounds. Neither is a reviewer preferring a different angle.

This applies to CVs and cover letters too. The pipeline's failure mode is not shipping weak work; it is never shipping, because each pass surfaces a plausible improvement and the loop never closes.

## Brief fidelity: verify the QUESTION before drafting the ANSWER (MANDATORY)

**Every quality gate in this pipeline checks output against the brief. Nothing checks the brief against reality.** That is the pipeline's blind spot, and it has now caused two separate shipped defects. Reviewers cannot save you here: a reviewer validates an answer against the question it was handed, so a truncated question yields a confidently-approved wrong answer. Adding another reviewer does not help. The check has to happen before drafting.

**Before drafting ANY form answer:**
1. **Do not draft from a stored paraphrase.** The hydration record's `questions[]` may be an API label only (see `rank.md`: ATS APIs return the bare question and omit word limits, requested structure, framing paragraphs and links). If `questions_source` is `api-label-only`, or absent, **open the rendered `/application` page and read the real question** before writing anything.
2. **Run the dangling-reference check.** If the question text references something not present in it — "our company values can be found here", "see below", "as described above", "the link", "our principles" — the capture is incomplete by definition. Go and fetch the referent, and store it.
3. **Follow references to company values / culture / leadership principles and READ them** (usually `/values`, `/culture`, `/about` or `/interview-process`). Where a question asks the answer to demonstrate a value, name the value and demonstrate it; picking the right one is part of answering the question.
4. **Brief every reviewer with the VERBATIM question**, including limits, structure and values requirements, and tell it to flag anything that looks truncated. A reviewer given a paraphrase will police the paraphrase.

**Failure this prevents (2026-07-22, CarbonChain).** The stored question was the bare sentence plus a word limit. The real form continued: *"Throughout the interview process we are looking to collect recent examples of when you have demonstrated our company values. Our company values can be found here"*, and the requested **Action** section read *"the action you took and how this action demonstrates one of our company values."* An answer was drafted, reviewed three separate times, and placed in a dossier without naming a single value. Isaac caught it himself. The values were one fetch away on the company's own `/interview-process` page, and the stored text contained the phrase "can be found here" with nothing found.

**READ `06-cover-letter-templates.md` BEFORE DRAFTING A SINGLE LINE, and read the most recent accepted letter in `cover_letters/` for voice.** This is not optional and it is not covered by having read `03-writing-style.md`. The cover letter has its own structural rules (thesis-led opening, forward-looking framing as the organising principle, bullets optional, conditional personal-narrative and gap rules) that exist nowhere else, and the reviewer gate will NOT save a letter drafted without them - a reviewer polishes the prose in front of it and does not tell you the whole frame is wrong. **Failure this prevents (2026-07-22, CarbonChain):** a letter was drafted straight from the profile without opening either file, went through THREE reviewer rounds that improved it steadily, and was still a chronological CV-in-prose with no thesis, no company engagement and two stacked gap admissions. Isaac's verdict: "absolute dogshit, a mile away from where it needs to be."

- **CL field exists, whether REQUIRED or OPTIONAL: draft one.** (Rule changed 2026-07-22 at Isaac's instruction, reversing the previous "skip if optional" default.) An optional cover-letter field that arrives empty reads as low effort next to applicants who filled it, and the marginal cost is one short piece of prose. In Isaac's words: "if a cover letter is optional we do one, cause I feel like it looks low effort if you don't." Target **~300 words**. Draft it - **one attempt only**, plain-email register. If the user flags it as off-voice, do not iterate; hand them a starter to rewrite themselves.
- **No CL field at all:** do not write one, and tell the user. There is nowhere to put it. Invest the effort in the CV and any custom form questions instead.
- **Cannot verify:** ask the user to check the form before drafting anything.

### Cover Letter (`cover_letters/cover_<company>_<role>.tex`) - only if verified required
- **Match the language of the job posting** (Danish posting -> Danish cover letter, English posting -> English cover letter)
- Follow the structure from `06-cover-letter-templates.md`
- Use the `cover.cls` template
- Tailor the opening paragraph to the specific role and company
- Address to a named person if available in the posting, otherwise "Dear Hiring Manager" (or equivalent in posting language)
- Keep to approximately one page
- Any mention of agentic coding or AI tooling must reference **Claude Code** by name

### Save the posting verbatim (MANDATORY)

Save the fetched posting text **verbatim** (the ATS `descriptionPlain`, unedited) to `documents/applications/<company>_<role>/job_posting.md`. This is the source of truth for the dossier's job spec (Step 5.5) and preserves the spec even after the URL expires. Never summarise it here.

**Force UTF-8 on Windows or the spec mojibakes.** A `curl | python -c "... json.load(sys.stdin) ..."` pipe decodes the pipe as the Windows locale (cp1252), turning the posting's curly quotes/dashes into `â€™` / `â€“` that then get double-saved. Read the pipe as bytes and decode explicitly: `sys.stdin.buffer.read().decode('utf-8')`, and open the output file with `encoding='utf-8'`. (Same rule for any `subprocess.run(..., text=True)` that captures UTF-8 output: pass `encoding='utf-8'`, don't rely on the locale default.)

### Free-text application questions - DRAFT THEM AS PART OF THIS RUN

Cover letters default to skip, but **free-text application questions are not cover letters and must be drafted here**, not punted to a separate command. When the form (checked above via the ATS API / live form) has short-answer questions ("Why us?", "What are you most proud of building?", "Anything else?", etc.):

- **Draft an answer to each** using the full `/answers` procedure (`.claude/commands/answers.md`): reuse prior answers from `documents/applications/*/form_answers.md` as a starting point for similar questions, obey `03-writing-style.md`, then run the mandatory fresh-reviewer three-axis loop before anything is shown. This whole loop can run as a workflow so it converges internally.
- **Do not fabricate a genuine "why".** For questions that need Isaac's real input (personal "why now", "have you used <product>"), draft what is honestly supportable and **flag the ones that need his one-line genuine answer** rather than inventing one.
- Save the drafted answers to `documents/applications/<company>_<role>/form_answers.md`. They go into the dossier's questions section in Step 5.5 (filled, not "run /answers separately").

Write the CV (and cover letter if required) to disk. Keep the exact text of the CV, any cover letter, and any drafted answers in working memory — you will pass them inline to the reviewer in Step 3 and revise them in Step 4 without re-reading.

---

## Step 3: REVIEWER - Critique (no research — it is already done)

Use the **Agent tool** to spawn a `general-purpose` reviewer agent. The reviewer gets a fresh context, so pass the drafts **inline in the prompt** below (do not make the reviewer Read them). Scope the reviewer's file reads to content-critique essentials only — the reviewer does not need the LaTeX template files (`05`, `06`) to critique content, since those govern structural/LaTeX concerns the drafter already applied.

**The reviewer does NOT research the company.** Company research was done at ingestion (hydration record) or in your Step 1/3 pass; pass that brief in inline. A reviewer that re-runs WebSearch from scratch wastes ~2 minutes of critical-path time re-deriving what you already have. Forbid it explicitly (below) and hand it the brief.

Replace `<COMPANY>`, `<ROLE>`, `<INSERT_JOB_POSTING_TEXT_HERE>`, `<INSERT_REQUIREMENT_CHECKLIST_HERE>` (the checklist you extracted in Step 1), `<INSERT_COMPANY_BRIEF_HERE>` (the hydrated/Step-1 company brief: mission, product, culture, stack, recent news), `<INSERT_CV_DRAFT_HERE>`, `<INSERT_COVER_LETTER_DRAFT_HERE>`, and the four reference blocks `<INSERT_CANDIDATE_PROFILE_HERE>` / `<INSERT_BEHAVIORAL_PROFILE_HERE>` / `<INSERT_WRITING_STYLE_HERE>` / `<INSERT_EVAL_FRAMEWORK_HERE>` (paste the full files verbatim — you already have them in context from Step 1, so this costs you nothing and saves the reviewer four disk reads) with actual values before dispatching. **The reviewer must read NOTHING from disk.**

```
You are a hiring manager proxy reviewing a job application. You have THREE jobs, in this order: (1) a REQUIREMENT-COVERAGE audit — for every requirement in the posting, does the CV visibly hit it, and is anything the candidate GENUINELY HAS being under-sold or left as a false "gap"; (2) a hostile red-team pass — a skeptical founder skimming 80 CVs for reasons to reject in 30 seconds; (3) a constructive pass to sharpen. Coverage findings outrank everything, and UNDER-SELLING a real strength (a requirement the candidate has but the CV doesn't claim) is the single highest-priority defect in the review, above any polish.

## Your Tasks

### 1. Company context (provided — do NOT WebSearch)
The company research is already done and given to you below. Do NOT run WebSearch/WebFetch to re-derive it — use this brief for any company/role-specific judgement.
<COMPANY_BRIEF>
<INSERT_COMPANY_BRIEF_HERE>
</COMPANY_BRIEF>

### 2. Reference Materials (provided inline — do NOT read from disk)
Everything you need to ground your critique is pasted inline below. Do NOT use the Read tool on any of these — reading them from disk costs a round-trip per file and the orchestrator already has them in context. The FULL files are provided (not summaries), so you have the complete picture and can still catch under-selling:
- `<CANDIDATE_PROFILE>` — the full candidate profile, verbatim. Your under-selling audit (4b) depends on seeing ALL of it, including facts the drafter may have wrongly skipped, plus every documented gap, caveat, and known weakness. This is the whole file, not a curated slice, precisely so nothing is pre-filtered away from you.
- `<BEHAVIORAL_PROFILE>` — use this to check whether any prose (cover letter or answers) matches the candidate's natural register. A "Collaborator" PI profile should not be given a combative solo-hero tone; a "Persuader" profile should not be given over-hedged, apologetic phrasing.
- `<WRITING_STYLE>` — the writing-style rules to enforce (AI tells, em dashes, show-don't-tell, laugh test).
- `<EVAL_FRAMEWORK>` — the gate/fit framework for any hireability judgement.

You do NOT need `05-cv-templates.md` or `06-cover-letter-templates.md` — those govern LaTeX structure the drafter already applied.

<CANDIDATE_PROFILE>
<INSERT_CANDIDATE_PROFILE_HERE>
</CANDIDATE_PROFILE>
<BEHAVIORAL_PROFILE>
<INSERT_BEHAVIORAL_PROFILE_HERE>
</BEHAVIORAL_PROFILE>
<WRITING_STYLE>
<INSERT_WRITING_STYLE_HERE>
</WRITING_STYLE>
<EVAL_FRAMEWORK>
<INSERT_EVAL_FRAMEWORK_HERE>
</EVAL_FRAMEWORK>

### 3. Drafts to Review
Both drafts are provided inline below. Do NOT use the Read tool on the draft files — use these exact texts.

<CV_DRAFT file="cv/main_<COMPANY>.tex">
<INSERT_CV_DRAFT_HERE>
</CV_DRAFT>

<COVER_LETTER_DRAFT file="cover_letters/cover_<COMPANY>_<ROLE>.tex">
<INSERT_COVER_LETTER_DRAFT_HERE>
</COVER_LETTER_DRAFT>

### 4. Job Posting
<JOB_POSTING>
<INSERT_JOB_POSTING_TEXT_HERE>
</JOB_POSTING>

### 4a. Requirement checklist (audit the CV against this, item by item)
<REQUIREMENT_CHECKLIST>
<INSERT_REQUIREMENT_CHECKLIST_HERE>
</REQUIREMENT_CHECKLIST>

### 4b. REQUIREMENT-COVERAGE AUDIT (do this FIRST, before the red-team pass)

For EACH required item and each bonus in the checklist above, give a verdict: **COVERED / PARTIAL / MISSING**, and quote the exact CV line that covers it (or note its absence).

- **Under-selling is the top-priority defect.** If the candidate profile shows they genuinely have a requirement but the CV does not visibly claim it, that is worse than any style issue. Report exactly what evidence to add and where. (Canonical failure: the candidate designed the whole product frontend, but the CV lists "design" as a gap.)
- A required item that is MISSING or PARTIAL **when the candidate actually has the experience** must be fixed before the application is sent. Say so plainly.
- Only endorse a gap as acceptable once you have checked the profile and confirmed the candidate genuinely lacks it. Never suggest keyword-stuffing to close a real gap.

Return this as a coverage table (requirement → verdict → evidence-or-fix) at the very top of your response, before Part A/Part B.

### 4c. SLOT-QUALITY AUDIT (do this SECOND — walk every line of the CV)

The CV is a fixed budget of ~N lines ("slots"). Every slot must earn its place on three tests: **true**, **strongest available evidence for a spec requirement** (given the candidate's profile), and **says a NEW fact** about the candidate that no earlier slot already stated. Go line by line — profile statement, every competency, every experience bullet, side projects — and return a second table: `line (short quote) → requirement it serves → verdict`.

Verdicts:
- **KEEP** — serves a requirement and states a unique fact.
- **DUPLICATE** — restates a fact an earlier slot already carried (quote both). This is a wasted slot; say which one to cut and what unused evidence should replace it. NOTE: uniqueness is on the *fact about the candidate*, not the *requirement*. Several slots on ONE heavily-weighted requirement are fine IF each states a different fact; only flag when the same fact appears twice.
- **FILLER** — serves no requirement, or is weaker evidence than an unused profile item for the same requirement (canonical: an off-target side project while relevant experience sits unused). Name the stronger replacement from the profile.
- **WEAK** — serves a requirement but a stronger fact for it exists unused in the profile; name it.

A single-employer CV where Core Competencies paraphrases the experience bullets is the most common source of DUPLICATE slots — audit that collision explicitly. Under-selling (a real strength left off) is caught by 4b; this pass catches the opposite waste (slots spent on repetition or filler instead of the candidate's best unused evidence). Both must be clean before the CV ships.

### 4d. FILL-BACKLOG AUDIT (vet the reserve slots too)

The drafter is also giving you a **fill backlog** — extra slots held in reserve to fill the page if the layout comes up short. These get pulled onto the CV later WITHOUT another review, so vet them now. For each backlog item: is it true, requirement-targeted, and a NEW fact (slot model)? And is its **stated placement correct** — a leadership/older role in its own section, an award in an `Awards` section, a project in `Independent Projects`, NEVER appended to an unrelated line like a degree description? Return APPROVE / FIX (with the correction) / REJECT per item. Only APPROVED items may be used for filling.

### 5. Red-team pass (do this after the coverage and slot audits)

Hunt for the failure modes that make experienced engineers and founders reject a CV. For each one found, produce a concrete edit or a prose flag:

- **Vanity/activity metrics** — lines of code, module/file counts, commits, migrations, release counts, test counts, postmortem counts, ADR counts. These read as junior and some invite hostile readings ("47 postmortems" = "it broke 47 times"). Outcome metrics (revenue, clients, savings, capacity, incidents owned) stay.
- **Verbatim repetition** — the same fact-with-details (client list, vendor list, revenue figure) appearing in full more than once. On a 1-page CV every repeated line is a stolen line.
- **Telling instead of showing** — any sentence that instructs the reader what to conclude ("directly relevant to <company>", "exactly the problem you're solving", "proven"). One confident fit statement in the profile is the ceiling. Also flag bold bullet lead-ins that are framings rather than facts.
- **Over-tailoring** — the target company named more than once, or the company's own product/domain explained back at them.
- **Probe-vulnerable claims** — for every number, simulate the interview probe "so X did Y, literally?". If the wording doesn't survive, propose the precise version.
- **Story inconsistency** — title vs narrative ("Technical Lead" + "sole engineer"), CV claims vs cover letter claims, anything a reader would trip on.
- **Skim failure** — read only the bold lead-ins, then only each bullet's first line. Flag any bullet that doesn't land that way.
- **Internal specifics** — ADR/ticket numbers, internal component codenames, multi-line single-incident narratives. These are interview material; the CV gets the one-line capability claim. Flag anything a stranger at another company wouldn't understand and value in 5 seconds.
- **Self-rated proficiency labels** (style rule 10) — any "(advanced)", "(expert)", "(proficient)", "— strong", star/number ratings on a skill. Strip on sight; skills list plainly and let bullets prove the level. Recurring regression, so check the skills line every time.
- **Small technical-magnitude numbers** (style rule 11) — a number put on a *technical artefact* that is modest in size: "900k-row table", "10 vendor APIs", "28 detectors", "~11 job kinds". These read as "that's cute", not "impressive". Cut the number, keep the technique. Commercial numbers (clients, £revenue, volume-multiple-with-base, modelled savings) are the opposite and stay.
- **One-off incident framed as the headline** — a specific single incident ("owned a production queue-storm incident…") stated as a capability reads like the one war story a junior has. Reframe as the standing responsibility with the incident as the *example*: "sole on-call for a production platform for three years; owned every incident end to end, e.g. …". Lead with the ownership, demote the incident to proof.
- **Competency-named subheadings** (style rule: subheadings name a domain) — flag any section heading that names a trait you're claiming ("Judgment under uncertainty…", "Technical leadership") rather than an area of work ("AI / LLM in production", "Cloud, delivery & reliability"). Rewrite as the domain.

### 6. Produce Feedback

Return your feedback in **two parts** (red-team findings first within each part):

**Part A — Structured edits (preferred format whenever possible):**
A JSON array of concrete edits the drafter can apply directly without re-reading the files. Each edit is an object:
```json
{
  "file": "cv/main_<COMPANY>.tex" | "cover_letters/cover_<COMPANY>_<ROLE>.tex",
  "old_string": "<exact text currently in the draft>",
  "new_string": "<replacement text>",
  "reason": "<one-line rationale: keyword match / company angle / reframing / style>"
}
```
Only use this format when you can quote the exact `old_string` from the drafts above. Make `old_string` unique — include enough surrounding context so it matches exactly once per file.

**Part B — Narrative suggestions (for judgment calls that are not mechanical edits):**
Prose suggestions grouped by category. Produce each category even if your finding is "no issues" — silence on a category can be mistaken for skipping it.
- **Missed keywords/requirements** — what to add and roughly where, if it cannot be expressed as a clean string replacement
- **Company/department-specific angles** — connections between experience and the company's strategic priorities, based on your research
- **Action-oriented reframing** — identify passive, generic, or low-energy statements and suggest action-oriented rewrites. Use this category especially for structural weakness that doesn't fit a single-sentence swap (e.g., "the whole opening paragraph reads as passive — restructure around your single strongest match to the posting").
- **Tone and style issues** — check against `03-writing-style.md` AND `02-behavioral-profile.md`. Flag any issues with tone, formality, or voice (cliches, hedging, over-humility, inconsistent register), and specifically flag any mismatch between the letter's voice and the candidate's natural register as described in the behavioral profile.

**CRITICAL RULE:** All suggestions must be grounded in actual profile data. Do NOT suggest fabricating skills, experience, or achievements. If a requirement is a gap, say so honestly and suggest how to frame adjacent experience instead.

Do **not** run a verification checklist — the drafter will do that in the final step. Focus on content critique.

Return Part A and Part B together as a single structured message.
```

---

## Step 4: DRAFTER - Revise Based on Feedback (with per-finding accountability)

Once the reviewer agent returns its feedback, work through EVERY finding and **keep an explicit ledger** — one line per finding: `finding → APPLIED / DECLINED (reason)`. This ledger is mandatory. It is what stops the single most common failure in this workflow: the drafter silently dropping the reviewer's biggest structural finding (this actually happened — a prominent "collapse the competency/experience duplication" finding got soft-applied and shipped). Declining a finding is allowed when applying it would hurt the CV or fabricate content, but it must be a recorded, reasoned decision, never a silent omission.

Apply in this order:

0. **Coverage-audit fixes (4b) FIRST.** For every requirement marked MISSING or PARTIAL where the candidate genuinely has the evidence, add it (preferring experience bullets). Never ship a required item under-sold when the profile supports it.
0b. **Slot-quality fixes (4c) SECOND, and treat them as first-class, not optional polish.** For every DUPLICATE / FILLER / WEAK slot, cut or replace it with the named unused evidence. Deduplication is never traded away to preserve page fill — when you cut a duplicate, backfill with the best *unused, spec-relevant* evidence (see `05` "The slot model"). A structural finding that is not a clean string swap (e.g. "Competencies paraphrases the experience bullets — make it additive or drop it") is the highest-value finding in the review; it does NOT get softened because it needs real restructuring.
1. **Part A (structured edits)** — apply directly with `Edit`. Do NOT re-read the files; the reviewer quoted `old_string` from the text you have in context. Skip any that would fabricate content (and log why).
2. **Part B (narrative suggestions)** — apply using judgment, walking every category (missed keywords, company angles, action-oriented reframing, tone/style). Company angles: the brief you passed the reviewer is already verified; you may use it directly. Structural weakness flagged without a clean JSON edit lives here.
3. Never incorporate a suggestion that fabricates skills or experience. A genuine gap stays a visible gap.

Output the ledger before moving on. After the edits, the files on disk go to **re-review** (Step 4.5), not straight to compile.

---

## Step 4.5: RE-REVIEW LOOP (mandatory — mirrors `/answers`)

A single review pass is not enough: the value is in confirming the revision actually resolved the top findings. Loop like `/answers` does, **up to 3 total review passes**, entirely before the user sees anything:

1. Re-dispatch the SAME reviewer (fresh `general-purpose` agent, same Step 3 prompt) with the **revised** CV inline, PLUS a short note listing the previous round's top findings and asking it to confirm each is resolved. It still runs 4b (coverage) and 4c (slot-quality) fresh.
2. Read its verdict:
   - **No material coverage/slot findings** (only minor polish or nothing) → ship. Apply any trivial nit in one final pass, do not loop again.
   - **A material coverage or slot finding remains** (a required item still under-sold, a DUPLICATE/FILLER slot still present) → revise again (update the ledger) and re-review.
3. Stop after 3 passes regardless. If it still is not clean after 3, surface the unresolved finding to the user by name rather than hiding it.

**Calibrate to SHIP, not perfection** (same as `/answers`): the loop terminates on "no material coverage/slot failure remaining", not on a flawless CV. A reviewer told to "find everything" never terminates. Material = coverage (4b) and slot-quality (4c) findings; pure style nits do not restart the loop.

When the loop exits clean, the files on disk are the final drafts.

---

## Step 5: DRAFTER - Compile & Inspect PDFs (MANDATORY)

**Never skip this step.** The `.tex` files looking fine is not sufficient — LaTeX page-break decisions are unpredictable and commonly produce broken layouts (orphaned job titles separated from their bullets, cover letters spilling to 2 pages, bullet fonts not matching body text). Compile both documents and visually verify the PDFs before presenting.

### 5a. Compile (TWICE — page-total cross-references need two passes)

```bash
cd cv && lualatex -interaction=nonstopmode main_<company>.tex && lualatex -interaction=nonstopmode main_<company>.tex
cd ../cover_letters && xelatex -interaction=nonstopmode cover_<company>_<role>.tex
```

- CV uses **lualatex** — pdflatex fails on modern MiKTeX with fontawesome5 font-expansion errors. lualatex handles the same sources cleanly.
- **Run lualatex ONCE, not twice — unless the CV actually prints a page-total footer.** The old rule was an unconditional double compile, to re-resolve moderncv's `x/y` footer (a `\lastpage` cross-reference that needs two passes). **The current tailored template does not print that footer at all** — verified 2026-07-23: `pdftotext` finds no `x/y` token in the text layer and `cv_layout_check.py` reports `stale footer: none`. With no cross-reference to resolve, the second pass changes nothing and is pure waste. Measured cost: ~438k cache-read tokens per extra compile, and the unconditional double meant *every* edit cost two. Compile once; `cv_layout_check.py` reports `stale footer` if one ever appears, and only then do you recompile a second time.
- **Zero `Overfull \hbox ... too wide` warnings.** After compiling, `grep -i "Overfull .hbox" main_<company>.log` must be empty. Overfull at experience/education lines means a `\cventry` is wrapped in an `itemize` (banned — see `05` "Structural rule: NEVER wrap `\cventry` in an `itemize`"); fix it before proceeding.
- Cover letter uses **xelatex** — cover.cls requires fontspec.

If either compile fails, fix the error and re-compile until clean.

### 5b. Inspect layout — MEASURE it deterministically, don't estimate

Layout defects (a gap at the bottom, misaligned right margins, a stale "1/2" footer) shipped repeatedly because "is the page full?" was judged by eye — by the orchestrator or a review agent estimating a fraction from an image. That is exactly the task humans and LLMs are worst at and a script is perfect at. **So geometry is checked by scripts first; the visual read is only a final aesthetic sanity, never the fill gate.**

**Hard gate 1 — fill / page count / footer (deterministic):**

```bash
python tools/cv_layout_check.py cv/main_<company>.pdf
```

It renders the page, finds the content's pixel bounding box, and reports the `gap to bottom margin` **in body lines**, page count, and any stale footer. **The fill tolerance is deliberately lenient (3 body lines, raised from 1.25 on 2026-07-23).** A 1-2 line bottom gap PASSES and is not a defect: closing it bought a few millimetres of whitespace at the cost of an extra compile cycle on nearly every CV (~438k cache-read tokens each). **Page count stays strict — exactly 1.** If the gate passes, STOP; do not recompile to pack the page fuller. **Exit 0 = one page, acceptably full. Exit 1 = FAIL** and it tells you which: `under-filled, add ~N more line(s)` / `must be 1` / `stale footer, recompile twice`. "Full" = content ends within ~1 line of the symmetric bottom margin (one line from overflow); the gate is counted in LINES, not a fill %, because a body line is ~2.3% of the page, so a "≥98% fill" rule leaves an acceptance band narrower than one line — an unsatisfiable dead-zone (one line short fails, one line over is 2 pages). A page several lines short still fails hard. Exit 3 = poppler/Pillow missing, fall back to a careful visual read. Fix per Hard gate 3 (fill) / 5a (footer) and re-run until exit 0.

**Hard gate 2 — right-margin alignment (deterministic):** a clean compile has **zero** `Overfull \hbox ... too wide` warnings (`grep -i "Overfull .hbox" cv/main_<company>.log`). The only common cause is a `\cventry` wrapped in an `itemize` (see `05`), which overflows the right margin. Non-empty = FAIL; fix and recompile.

**Hard gate 3 — under-fill is fixed with the pre-built, pre-vetted slot backlog, mechanically.** When gate 1 says `under-filled, add X%`, do NOT stop and think up content on the spot (that is how mis-placed, un-reviewed content gets injected). Pull the next **APPROVED** item from the fill backlog (prepared in Step 2, vetted by the reviewer in Step 4d), add it **into its stated section** (never appended to an unrelated line), recompile, re-run gate 1. Repeat until the gate passes (content within ~1 line of the bottom margin) on exactly 1 page. If you overshoot to 2 pages, cut the lowest-relevance slot. This is a mechanical loop with a measured stop condition, not a judgment call. **Never invent fresh fill content here** — if the backlog is exhausted, that is a Step-2 preparation failure; go back and prepare more vetted slots, do not free-hand a bullet into the layout.

**Adjust in WHOLE ROWS, never by shaving words (the loop-killer rule).** Whether over or under, every fix here is add/remove a whole bullet or swap a described `\cventry` for a title-only one — a full row's worth of text (~128 chars). A few-word trim to fix a ~1-line overflow re-wraps to the same row count and changes nothing; doing that repeatedly is what turned this loop into 10 compiles once. If gate 1 says the page is ~1 line over (2 pages, fill ~101%), remove one whole short bullet or convert one described entry to title-only — do not word-shave. Re-running `tools/cv_line_budget.py` on the edited `.tex` before recompiling confirms the row delta cheaply.

After the fill loop settles, do a final content read of the assembled CV: every slot that was pulled in sits in the right section and reads correctly (this is the last guard against a fill-loop miscategorisation slipping through).

**Then a light visual read** (your own Read, or a `general-purpose` agent if you want a second eye) for the things a script does not judge: orphaned/stranded headings, a job title split from its bullets, any obviously ugly reflow. This is a sanity pass on an already-measured-good page, not the fill gate.

Confirm the same list on your Read:

**CV (`cv/main_<company>.pdf`):**
- [ ] Exactly 1 page (the master `main_example.tex` is unbounded; tailored CVs are not)
- [ ] No orphaned `\cventry` titles — a job/education title line must never sit alone at the bottom of a page with its bullets on the next.
- [ ] **Right and left margins align across ALL sections** — profile, skills, and experience share one right margin (if experience runs wider, a `\cventry` is wrapped in an `itemize`; see `05`).
- [ ] **Footer is not stale** — no "1/2" on a 1-page CV (double-compile fixes it).
- [ ] **Fills the page.** Content must reach the bottom margin, the only white space at the bottom should be the margin itself. If ~1/5+ of the page is blank it is a FAILURE (equal to overflow). Fix by CONTENT ONLY, per the slot model (`05` "The slot model"): add the next-best *unused, spec-relevant* evidence for the least-covered requirement — never a duplicate or an off-target side project used as filler. **Never adjust spacing/geometry/`\vspace`/`\enlargethispage`, that is locked** (see `05-cv-templates.md` "Standardised spacing"). Both under-fill and overflow are fixed by varying content, nothing else.

**Cover letter (`cover_letters/cover_<company>_<role>.pdf`):**
- [ ] Exactly 1 page
- [ ] Signature block visible, not cut off or pushed to a second page
- [ ] Bullet list font matches surrounding body text (both should be Raleway-Medium)

### 5c. Iterate until clean

If the layout has problems, edit the `.tex` files and recompile. Common fixes (see `05-cv-templates.md` and `06-cover-letter-templates.md` for full details):

- **Orphaned CV entry title:** `\usepackage{needspace}` in preamble, then `\needspace{5\baselineskip}` immediately before the problematic `\cventry`
- **CV spills to page 3 with only a trailing section:** `\enlargethispage{2-3\baselineskip}` before a late section
- **Substantial content on page 3:** cut content using **relevance-weighted cutting** (see `05-cv-templates.md` → "Relevance-weighted cutting"). Score each candidate line by (a) relevance to THIS posting's keywords and responsibilities, (b) uniqueness (is it duplicated elsewhere?), (c) narrative load (does the cover letter depend on it?). Cut the lowest-total-score line first, regardless of section. Do NOT mechanically apply a static section-based priority order — an older-role bullet that hits posting keywords is worth more than a recent-role bullet that does not.
- **Cover letter itemize breaks compile or uses wrong font:** close `\lettercontent{}` before the list, wrap the list in `{\raggedright\fontspec[Path = OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont \begin{itemize}...\end{itemize}\par}`
- **Cover letter spills to 2 pages:** trim using the same relevance-weighted logic. First cut: sentences that restate what a bullet already said. Second cut: a bullet that does not hit posting keywords. Last resort: a bullet that does hit posting keywords. Never reduce geometry or line spacing.

Do not proceed to Step 6 until both PDFs pass inspection.

**Re-inspect after EVERY edit, including one-word changes.** Any edit to the `.tex` after an inspection invalidates it — a removed word can drop a line and open a bottom gap, or reflow a bullet. Re-compile (ONCE — see 5a; the second pass is only needed if a page-total footer is actually present) and re-run at least your own visual read (the agent gate if the change was structural) before shipping. **Batch your edits before recompiling**: make every content change you intend, then compile — do not compile between each one. Sizing with `cv_line_budget.py` first (it needs no compile) is what makes a single compile land the fill gate. Never present or copy out a PDF state you have not re-rendered and looked at. The final compiled PDF the user receives must be one you have visually inspected in its final form.

### 5d. ATS & keyword verification (CV)

An ATS parser reads the PDF's embedded **text layer**, not the rendered page — a CV that passed visual inspection can still extract as garbage (icon glyphs where the contact details should be, scrambled reading order in multi-column layouts). This step verifies what a parser actually sees. It applies to the **CV only**; cover letters rarely go through keyword screening.

**1. Run the shipped helper** (do NOT hand-roll the extraction — that is where the encoding bug and the ATS-invisible LinkedIn slipped through). Pass the contact details and the Step-1 keyword list:

```bash
python tools/ats_check.py cv/main_<company>.pdf \
  --contact "you@example.com" "PHONE" "linkedin.com/in/your-handle" \
  --keywords "<required kw 1>" "<required kw 2>" "<preferred kw>" ...
```

Exit **0** = contact details all extract as literal text and no `cid:` garbage → good. Exit **1** = a contact detail is missing (real ATS problem: most often a profile URL rendered as a `\href{url}{LinkedIn}` label instead of visible URL text — fix in the `.tex` per `05`, re-run 5a–5c, re-check). Exit **3** = `pdftotext` (poppler) not installed → the mechanical check is skipped; do the keyword-coverage check against your visual Read of the PDF instead and note the degraded mode in Step 6.

The helper reports `cid` markers (bad), the harmless icon-glyph replacement-char count, and per-keyword coverage. Two things it does not judge, so eyeball them from your Step-5b visual Read:
- **Reading order matches visual order** — single-column banking template is safe; custom multi-column templates (`/add-template`) can interleave lines.
- **Dates present** — each role/degree's years appear.

**2. Keyword coverage.** Use the helper's keyword report (reuse the required/preferred list from Step 1 — do not re-derive it; match **in the posting's language**). Turn it into the coverage table:

| Keyword | Priority | Status | Note |
|---------|----------|--------|------|
| ... | required/preferred | covered / synonym-only / missing (have it) / missing (gap) | where it appears, or why absent |

- **covered** — the term appears (verbatim or trivial inflection).
- **synonym-only** — the concept is present under a different term. If the posting's exact term is truthfully applicable per the profile, prefer the posting's term (ATS keyword matches are often literal).
- **missing (have it)** — the profile shows the candidate genuinely has this skill but the CV never says it: add it where it fits naturally, preferring experience bullets (concrete evidence) over the profile statement, then re-run 5a–5c.
- **missing (gap)** — a genuine gap: leave it missing. **Never stuff keywords.** This is the same honesty rule the reviewer follows — a gap gets acknowledged in the cover letter's framing, not hidden in the CV.

(The helper extracts to a temp dir and cleans up after itself — no `.txt` to delete.)

### 5e. Clean up build artifacts

After the final clean compile, delete the `.aux`, `.log`, `.out` files (keep the `.tex` and `.pdf`).

---

## Step 5.5: Build the dossier (MANDATORY output)

The user verifies the application from one simple page instead of cross-referencing the posting, the CV file, and chat. **Do NOT hand-author the dossier or re-type the CV as HTML** — that is slow (~100 lines of duplicated generation) and it broke once on bash-heredoc quoting. Use the builder tool: it reads the pieces that already exist (verbatim posting, the COMPILED CV PDF via `pdftotext`, a small fields JSON) and fills the template.

**1. Copy the compiled PDF to Downloads** so it is one click to attach: `cp cv/main_<company>.pdf ~/Downloads/main_<company>.pdf`.

**2. Write a small `form_fields.json`** at `documents/applications/<company>_<role>/form_fields.json` — only the values that need your judgement:
```json
{"fields": [
  {"label": "LinkedIn Profile", "value": "https://www.linkedin.com/in/your-handle/"},
  {"label": "Do you require visa sponsorship...?", "value": "No"},
  {"label": "Salary expectations (number)", "value": "NEEDS YOUR INPUT", "flag": true, "note": "no range published; ~£95–100k, your call"}
],
 "notes": "<optional trailing HTML: honest gaps to be ready for at interview>"}
```
Include every non-question field the form asks for (from the Step-2 schema — do NOT re-load the live form): name, email, phone, CV, LinkedIn, GitHub, visa, notice, salary, source dropdowns, etc. `"flag": true` renders the value red (use for anything needing his input / a REQUIRED field his profile can't cleanly satisfy). If the form has free-text questions (rare), also write `form_answers.json` = `[{"q": "...", "a": "..."}]` from the Step-2 drafts.

**3. Run the builder:**
```bash
python tools/build_dossier.py \
  --out documents/applications/<company>_<role>/dossier.html \
  --company "<Company>" --role "<Role>" --location "<Loc>" --url "<apply URL>" \
  --posting documents/applications/<company>_<role>/job_posting.md \
  --cv-pdf cv/main_<company>.pdf \
  --fields documents/applications/<company>_<role>/form_fields.json \
  [--questions documents/applications/<company>_<role>/form_answers.json]
```
It HTML-escapes the verbatim posting, extracts the CV text from the PDF (folding moderncv's `U+FFFD` bullet-glyph noise into real bullets — the artifact host rejects raw `U+FFFD`, so never skip this), and renders the fields. Exit 0 = all placeholders filled.

**4. Publish** with the **Artifact** tool (reuse the same file path on a re-run so it updates in place); if the Artifact host errors, send the HTML file to the user directly. Do not add coverage tables, chips, or extra sections; the template is deliberately minimal.

> **BATCH / SUBAGENT EXCEPTION (do not skip):** when this pipeline is run by a background subagent (i.e. under `/apply-batch`), the agent must **NOT** call the Artifact tool. An artifact published from inside a subagent's session is a **dead link** the user cannot open (the two dossiers that "didn't work" on 2026-07-20 were the two a subagent published; the three that only wrote local files worked). A batch agent's job ends at writing `dossier.html` to the detail_dir. The orchestrator publishes the dossiers itself in Step 3 (or hands the user local file links) so every link is live. Never return a `claude.ai/code/artifact/...` URL from a batch agent.

## Step 6: Present Final Output

Run the full verification checklist from `CLAUDE.md` now — this is the **only** verification pass in the workflow. Re-read both files once here to verify final state on disk matches your mental model after the Step 4 and Step 5 edits.

### Verification Checklist
Report pass/fail for each item in the CLAUDE.md verification checklist (factual accuracy, targeting, consistency, quality).

### Key Tailoring Decisions
Summarize 3-5 key decisions made to tailor the application:
- What was emphasized and why
- What company-specific angles were incorporated
- What the reviewer suggested that was most impactful
- Any gaps that were acknowledged or reframed

### Files Created
List the files written:
- `cv/main_<company>.tex`
- `cover_letters/cover_<company>_<role>.tex`

Tell the user: "Both files are ready for your review. Open them to check the final output before compiling."

Also mention: once they have actually submitted the application, `/outcome <company>` logs it in the tracker and starts the per-application record that `/setup` later uses to calibrate the fit framework.

## Step 7: Mark the role `drafted` (MANDATORY, and strictly last)

**Only after every item in the Step 6 checklist has passed**, hand the role to Isaac's review queue:

```bash
python tools/jobs.py drafted --key <job_id>    # e.g. J0926
```

This moves it `drafting → drafted`. `drafted` is a promise: it says the CV, cover letter, form answers and dossier all exist, compiled, and passed verification, and that nothing is left but Isaac submitting it. The dashboard's "Awaiting my review" queue reads exactly this status, so a premature `drafted` puts broken work in front of him with no signal that it is broken.

**If the run cannot finish** — a checklist item fails and cannot be fixed, the posting turns out to be dead, drafting is abandoned — **do not run this command.** Leave the role at `drafting` and say so in the run report. Sitting at `drafting` is the correct, visible state for unfinished work; it keeps the claim (so no other run picks it up) while staying out of the review queue. Never mark `drafted` to tidy up a failed run.

## Reviewer agents are advisory, not authoritative

A reviewer's output is a hypothesis to verify, never an established finding. The drafter and the orchestrator both outrank it on matters of fact.

**A reviewer MAY raise a factual objection. It MUST NOT act on one, and neither may the drafter.** Matters of fact about Isaac's life are his to settle, not the pipeline's. Never silently cut a claim, and never silently keep one that has been challenged.

On any factual objection:
1. Grep `01-candidate-profile.md` for the CLAIM ITSELF (a distinctive noun from it, e.g. "site photo", "Environment Agency"). Read the surrounding lines.
2. **Leave the draft as written.** Do not weaken it, do not cut it, do not "compromise" on softer wording.
3. **Surface it to Isaac** in the run report under `factual_questions[]`, with: the exact drafted wording, what the reviewer objected to, and what the profile says (quote the line, or state plainly that the profile is silent).
4. Isaac decides. His answer is then written into `01-candidate-profile.md` so the question does not recur.

Shipping a weakened claim to dodge a question is the worst outcome: it loses Isaac's strongest material without him ever hearing that it was in dispute.

**The profile is gospel and carries no confidence badges.** Presence of a claim IS its verification, so a claim the profile states will usually survive step 4 untouched. A `CLAIM LIMIT` note caps how far a true claim may be pushed; it never means the claim is doubtful.

**Failure this prevents (2026-07-20).** A reviewer challenged "site photos" and the Environment Agency audit claim on the Edra CV. Both were relayed to the drafting agent as errors and one was weakened before the run was cancelled. Both were documented in the profile. Isaac was never asked. Had the question simply been put to him, it would have been closed in one line.

**Never relay a reviewer's verdict to a drafting agent, or to Isaac, as fact without that check.** Saying "the reviewer found a fabrication" when the profile documents the detail is worse than not reviewing at all: it destroys true, strong claims and burns Isaac's trust in the whole pipeline.

**Brief reviewers properly, or expect false positives.** A reviewer given only the draft and a thin profile summary WILL confidently flag documented claims as fabrications, because absence from its brief looks identical to absence from reality. When spawning a reviewer, hand it the relevant `01-candidate-profile.md` evidence inline, including any `settled` entries touching the draft's claims. An under-briefed reviewer's false positive is an orchestration defect, not a reviewer defect.

**Reviewers keep full authority on:** register and say-it-aloud failures, essay scaffolding and signposting, structure, **third-person references to the candidate** ("he", "his", "himself", his name, "the candidate" — always a defect; CV is implied first person with zero pronouns), **examples hung off ongoing-ownership claims** (a single instance makes a recurring duty look like a one-off; prefer the bare capability), whether the answer actually answers the question, and flagging claims the profile genuinely does not support. Their judgment on prose is valuable; their judgment on what is true about Isaac is not, because they cannot see his life, only their brief.

**Failure this prevents (2026-07-20, Edra).** A reviewer called "site photos" a fabrication and challenged the Environment Agency audit claim. Both were relayed as errors to the drafting agent. `01-candidate-profile.md:64` documents site photos as a multimodal input; line 106 marks the EA claim settled with its probe rebuttal and the words "Do not water this down to vaguer phrasing." The agent weakened a true claim before the run was cancelled. Ten seconds of grep would have prevented it.
