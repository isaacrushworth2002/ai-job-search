# Job Evaluation Framework

<!-- SETUP: Skill match areas and career goals are personalized by running /setup -->

## How to evaluate a role (two stages)

Fit is assessed in two stages, in this order. Do not blend them into one number.

**Stage 1 - Hireability gate (necessary condition).** Would this employer actually hire Isaac, given his skills, experience, and knowledge? This is the primary axis, because a role he cannot get is worth nothing regardless of pay or product. Assess whether he clears the role's **hard requirements**:
- Hard requirements are the explicit must-haves plus the years-of-experience and seniority bar. Isaac is ~3 years post-grad (mid-2026).
- Gate outcomes. **Years-of-experience is graduated by the size of the shortfall against his ~3 years (mid-2026), and an explicit "N+ years" floor is a HARD screen, not a soft preference — do not wave a 2-year shortfall through as "mild".**
  - **PASS** - no hard requirement he misses. Years asked is **≤4 (within ~1 year of his ~3)** or unspecified, seniority is mid / founding / product level, and the must-have stack is one he has. No years penalty.
  - **STRETCH** - a real but landable reach, penalty scaled to the overshoot:
    - **~5 years asked, OR an open-ended "5+ years required" floor** (he is ~2 years under a *stated* bar — this is the MBN case): STRETCH with a **−15** penalty AND **Experience Match capped ≤65**. A stated "5+" floor is exactly what an ATS or first-pass recruiter screens on; being two years under it is not a rounding error. This must visibly pull the score down, not sit at 86.
    - A **"Senior" title with a moderate bar and no hard 5+ floor**: STRETCH −10.
  - **FAIL** - a near-certain auto-screen: **6+ years asked (a ~3-year shortfall)**, Staff/Principal seniority, a must-have stack he lacks (deep ML/model training, C++/Rust/Go, embedded, native mobile, and — per the weak-match list — AWS/GCP or a RAG/agentic core), or a fundamentally different discipline (e.g. research scientist). Capped hard.
- **Split-role rule (important):** a *core, required* responsibility in his weak area is a FAIL **even when another part of the role fits.** If a role asks him to both build/train ML models AND do LLM-app work, the ML-modelling half is a hard must-have he cannot cover, so partial fit on the LLM half does not rescue it - it FAILs, it is not a STRETCH. The test is whether the missing competency is *core and required* (they will screen on it) versus *nice-to-have*. A single hire expected to own a weak-area workstream is a FAIL; a role where the weak-area skill is genuinely optional is not. Do not give partial credit that lets a should-be-screened role sit in the applyable band.
- Soft requirements (the long "nice to have" list) never gate. Missing them only lowers the fit score in Stage 2.

**Stage 0 - HARD EXCLUDES, checked in the posting BODY before scoring anything.** These are binary and cost nothing to check, but **none of them are visible from a job title**, so a role can only be excluded once its text is on disk. Scan for them first and stop; do not spend a fit assessment on a role that fails here. A 2026-07-22 pass over ~730 postings found every one of these hiding behind a plausible engineering title:

| Exclude | What it looks like in the body |
|---|---|
| **Not a job** | A paid training course sold as a vacancy ("£2,795 self-funded, job guarantee, placements up to £35k"). Several were titled "Trainee/Junior AI Engineer". |
| **Contract / freelance** | Employment type Contract, FTC, day-rate, outside-IR35, umbrella, hourly, B2B, part-time, internship, volunteer. Also contractor *marketplaces* (Proxify, A.Team, Lemon.io, Toptal-likes) that advertise as permanent roles. |
| **Below the salary floor** | Published range topping out under the floor. Titles routinely oversell: "Senior Engineer" at £50-65k, "Product Engineer" at £37.5-42.5k. |
| **Wrong level** | Explicitly graduate / new-grad / junior / 0-2 years, or a graduate scheme wearing a product-engineer title. |
| **Wrong location** | Body contradicts the listing header. Seen: London header, body says New York, Boston, San Francisco ("must relocate"), Gurgaon, Ho Chi Minh City, Amsterdam, Cambridge, Newcastle, Watford, Windsor, Oxfordshire, Bristol. Also EU-residency or US-only (E-Verify/ITAR) requirements. |
| **Language** | Professional fluency in French, German, Italian, Dutch, Arabic etc. (common on regional AI-agent seats). |
| **Clearance** | Active SC/DV clearance stated as essential (eligibility is fine; *holding* it is not). |
| **Not a vacancy** | Talent-pool registers, speculative "future openings" posts. |

Record the specific reason in `rank_verdict` (e.g. `Excluded: contract employment type [gate FAIL]`) so it is never re-evaluated.

**A hard exclude in the body always beats an attractive title, stack or salary.** The most common failure is scoring the stack match first and never reading down to the employment type or the office city.

**Employment-type gate (hard, checked before anything else).** Isaac wants **permanent full-time work only** and has no interest in contract work. A posting that is day-rate/hourly contract, inside or outside IR35, umbrella, fixed-term (FTC), interim, temp, maternity/paternity cover, part-time, freelance, or an internship is **excluded outright** — not scored low, excluded, the same way a location FAIL is. Report it under "Excluded" with the reason, and never let a high skills match pull it back into the ranking. A day rate in the posting ("£600–700 per day"), an IR35 reference, or a stated contract duration in months is a reliable signal even when the employment type is not labelled.

*Failure this prevents:* on 2026-07-21 a `/rank` batch put a 3–6 month day-rate contract at Oscar Technology into the Strong Fit shortlist at 75, purely on stack match, because no rule excluded contracts.

**One-live-application-per-company gate (hard, added 2026-07-22 at Isaac's instruction).** **If Isaac has an outstanding application at a company, no second application goes to that company until the first one is REJECTED.** Not a flag, not a warning: excluded from selection, the same as a contract or a location FAIL. Isaac's words: "if I've already applied to a company I am not applying again until they reject my previous application."

- **The test is the HIRING COMPANY, not the listing.** Two roles at the same employer are blocked. A second role at the same employer surfaced through a different job board is blocked. The same role reposted is blocked.
- **Recruitment agencies are EXEMPT.** An agency is not the employer. Applying through Jack & Jill for Parsewise and again through Jack & Jill for a different end client is fine, because those are two different companies hiring. Isaac confirmed 2026-07-22 that repeat applications through the same recruiter are welcome. Block on the **end client**; if the end client is undisclosed, treat the listing as unblocked but note the risk. See § Agencies below for how this is actually resolved.
- **The block lifts on rejection**, not on time passing and not on silence. A `rejected` outcome in the tracker frees the company; an `applied` one does not, however old.
- **The block is computed at SELECTION time, never baked into the score.** This gate is a property of *application state*, not of *fit*, and application state is dynamic — it changes the instant the blocking application is rejected. So it is enforced live by `select` (which pulls blocked roles into a separate `blocked_open_company` list while leaving their `rank_score` and `rank_verdict` untouched), and **never by writing the block into a role's score or verdict.** `rank_score` is a pure fit number and must stay one. Do NOT force a blocked role's score to 0, do NOT add `gate FAIL` for a block, and do NOT write `BLOCKED: live application at …` into `rank_verdict`. Doing so freezes a dynamic condition into a static value: when the block lifts, the true fit is gone and the role stays buried until someone notices and re-ranks. *Failure this prevents (2026-07-24, Dex):* a scoring agent baked `"BLOCKED: live application at Dex"` + score 0 into four roles that `select` was *already* excluding correctly; one (Founding Product Engineer, a genuine 72 "Good Fit") sat invisible at 0 until Isaac questioned it. The block was being enforced twice — once correctly and dynamically, once destructively and permanently. There is no `on_hold` status and there should not be one: a stored status goes stale the same way a baked score does, whereas the live `select` computation self-corrects on rejection with no sweep.
- **This supersedes the old surface-with-flag behaviour** in `apply-batch.md` rule 5, where a same-company-different-role candidate was shown with a `⚠ already applied` marker and left selectable. It is now an exclusion. Report it under "Excluded" with the company and the outstanding role named.
- **Practical effect:** run the outstanding-application list before selection and drop every candidate whose company appears with a status other than `rejected`. As of 2026-07-22 that blocks AURORA, Axle Energy, Client Server, Digital Waffle, Edra, Electric Twin, ElevenLabs, Granola, Hub.xyz, MBN Solutions, Octopus Energy, Pharosyn, SR2, Tech Talent Network, limitless and trg. Tracebit and incident.io are free again, both having rejected.

*Why:* a second application while the first is live splits the reader's attention, looks scattergun to anyone who notices both, and wastes drafting effort on a company already deciding. Octopus was the trigger: a fully-prepared Electroverse application was parked because a Senior AI Engineer application there was still outstanding.

## Agencies: an agency is not an employer

A large share of the funnel is recruitment-agency listings, and almost every rule in this file behaves differently for them. **The listing's `company` field is the agency; the employer is the end client.** Conflating the two breaks the one-live-application gate, batch dedupe, company research, the direct-route rule, and the thin-spec cap all at once — so resolve the employer FIRST, before any other test.

**Resolution is implemented, not improvised.** `tools/jobs.py` exposes `effective_employer(company, title)`, backed by the registry in `job_scraper/agencies.json`, and `select` already uses it for both blocking and dedupe. Use it rather than re-deriving the logic per run.

### Recognising an agency
- **The registry** (`job_scraper/agencies.json`) is the authority. It holds ~150 firms seen in this funnel. **Add to it whenever a listing turns out to be an agency** — it is a data file precisely so this needs no code change.
- **Body language of an agency ad:** "our client", "my client", "we are working with", "on behalf of", "a leading…", "our partner", a named consultant with a direct dial, or a role advertised with no company website anywhere in the text.
- **Name patterns** (*Recruitment*, *Talent*, *Resourcing*, *Search*, *Selection*, *Staffing*, *Associates*, *Partners*) are a **hint to check, never a conclusion.** Real employers pattern-match too: **G-Research, Baringa Partners, Accenture, Capgemini, Tata Consultancy Services, John Lewis Partnership and Chambers and Partners are employers and must never be added to the registry.** When the name is ambiguous, read the body.

### Finding the end client
- Agencies that disclose it usually put it in the **title**: `<Role> (<comp>) at <Client>` — the Jack & Jill house style. That is where `end_client()` reads it.
- **"at a VC-backed enterprise AI platform" is a description, not a name.** Generic descriptors (*stealth*, *Series B*, *well-funded*, *fast-growing*, *scale-up*, bare *platform*/*company*/*fintech*) count as **undisclosed**. Recording prose as the employer is worse than recording nothing: it can never match a real company, so the gate silently stops working while reporting that it resolved.
- Otherwise check the body for the client's name, product, or a give-away detail.

### What follows from the resolution
| Situation | Behaviour |
|---|---|
| Agency, **client named** | Gate, dedupe and research key on the **client**. Two roles from one agency for two different clients are two different employers and both stay eligible. |
| Agency, **client undisclosed** | **Never blocked** — the employer is unknown, so no collision can be proven, and agencies are exempt regardless. **Flag it** (`employer_unknown`). Also a **thin spec: cap 75**, because the company cannot be researched, verified, or confirmed to be a real vacancy. |
| Not an agency | Normal behaviour: block and dedupe on the company. |

- **Batch dedupe still keys on the agency for undisclosed listings**, so one batch does not go out entirely through a single recruiter. That is a variety preference, not the gate.
- **Prefer the direct route.** When the end client is identified, check whether they run their own board (`greenhouse.io/<slug>`, `lever.co/<slug>`, Ashby, their careers page). If they do, **apply direct and record the agency link as `listing_url`** — a direct applicant is cheaper to hire than one carrying an agency fee, and being submitted through two channels is actively harmful. Surface both routes rather than silently picking one.
- **Check the agency's own job board.** A role absent from the agency's own site is a strong signal of speculative CV-gathering rather than a live vacancy; note it in the verdict.

*Failure this prevents (2026-07-22).* The gate was keyed on the listing's company, so one live Jack & Jill application blocked **all fifteen** other Jack & Jill roles — each for a different end client — while `--dedupe-company` independently collapsed the agency's whole board to one role per batch. The documented exemption existed; nothing implemented it. A `/rank` pass over 636 postings reported 19 blocked roles when the true number was 4.

**Published-salary gate (hard exclude below the floor, hard demote below the preference).** Isaac's floor is **£70k** and he strongly prefers **£90k+** (see § Preference Alignment). Comp is listed there as the first tiebreaker, but a tiebreaker only sorts roles that already made the shortlist, so a sub-market role could rank in the 80s on stack match alone and reach the top 5. It must bite during scoring, not after. When the posting **publishes a range**:
- **Top of range below £70k → EXCLUDE outright**, like a contract or a location FAIL. He will not take it.
- **Top of range below £90k → cap the fit score at 70** and tag the verdict `(comp BELOW PREF: £Xk-£Yk)`. It stays applyable, because the floor is cleared and a range is sometimes negotiable, but it must never outrank a role that meets the preference. A capped role appearing above an uncapped one in a shortlist is a bug.
- **No published range → no adjustment, no penalty.** Most postings publish nothing and silence is not evidence of a low offer. Never infer a range from a job-board estimate: Adzuna and similar sites synthesise a number algorithmically, it is not an employer figure, and it must never be used to gate, score, or anchor a salary answer.

*Failure this prevents (2026-07-21):* Digital Waffle's Python Developer role advertised **£65-75k**, straddling the floor and well under the preference, and still ranked 83 and landed in a top-5 batch on requirement match alone. Isaac's reaction on seeing it: it "should have been way down our scoring list." Under this rule it caps at 70 and sorts below every role in the band.

**Spec-specificity discount (a vague spec matches everyone, so it must not outrank a detailed one).** A requirement-match score silently rewards postings that say very little. A detailed spec names things Isaac genuinely lacks and gets scored down for them; a generic one ("Python, React, cloud, good communicator") has nothing to fail on and sails to the top. So the ranking systematically floats the *least informative* postings above the best-matched real jobs. Correct for it explicitly:
- **Estimate the spec's information content, not just the match.** A posting under ~2KB of actual requirement text, or one with no named end client, no team description, no product detail, and no stated stage, is a **thin spec**.
- **Cap a thin spec at 75** and tag the verdict `(thin spec: low-confidence score)`. The score is a statement of confidence as well as fit, and there is no basis for high confidence here.
- **Recruitment-agency listings with no named end client are thin by default.** You cannot research the company, verify the stage, equity, team or comp, or confirm the role is real. Score the information you have, which is little.
- **Check the agency's own job board.** If the agency lists the role nowhere on its own site, treat that as a strong signal the posting is speculative CV-gathering rather than a live vacancy, and note it in the verdict.

**Ranking position is not the same question as whether to apply.** A thin or low-comp role can still be worth a ninety-second Easy Apply; what it must not do is consume a slot in an expensive drafting batch ahead of a better role. Rank on expected value, and let the *effort* the application demands decide whether a low-ranked role is still worth firing off. Never recommend parking a role merely because it ranked low, when applying to it is nearly free. In Isaac's words: "easy apply in no way encourages parking anything."

*Failure this prevents (2026-07-21/22):* Digital Waffle's Python Developer was 1.4KB of generic Python/React requirements from a recruitment agency with no named end client, and ranked **83** — third in a top-5 batch, ahead of nothing in particular and alongside genuinely researched roles. It scored high because there was nothing in it to disqualify anything, not because it was a good job. Route resolution later found the role absent from Digital Waffle's own board (19 other live roles present), so it may not be a real vacancy at all. Under this rule it caps at 75 for thin spec and 70 for comp, and sorts near the bottom — while remaining perfectly reasonable to Easy Apply.

**Stage 2 - Fit and preference (only for roles that pass the gate).** Score how well he matches, dominated by skills and experience, then sort the survivors by preference (comp, then product/mission, then founding-stage / AI-core / London / equity). Preferences break ties between roles he could actually get; they never rescue a role he cannot.

Score each posting against these five dimensions:

### 1. Technical Skills Match (0-100)
How well do the required/preferred skills align with the candidate's capabilities?

| Score | Meaning |
|-------|---------|
| 80-100 | Core requirements are primary skills |
| 60-79 | Most requirements match, 1-2 gaps that are learnable |
| 40-59 | Partial match, significant upskilling needed |
| 0-39 | Fundamental mismatch |

**Strong match areas:** Python (FastAPI, Pydantic, SQLAlchemy), React/TypeScript, SQL (SQL Server, PostgreSQL), Azure (Functions, AD, DevOps, App Insights), Claude API / LLM integration in production, multi-tenant SaaS architecture, REST/OAuth, CI/CD, event-driven ETL
**Moderate match areas:** React Native, mobile, **Docker (docker-compose for hermetic local dev — real but narrow; no production container orchestration)**, Postgres-specific advanced features, general data engineering / dbt-style tooling
**Weak match areas (hard gaps — treat as must-have failures, not learnable nice-to-haves):** Deep ML / model training (not applied ML — has done LLM integration but not built or fine-tuned models), C++/Rust/Go, embedded/systems programming, native mobile (Swift/Kotlin), formal distributed-systems roles at scale, **AWS and GCP (never used AWS, does not know GCP — Azure-only)**, **Kubernetes / container orchestration (Isaac confirmed 2026-07-23 he has not heard of it; docker-compose for local dev is NOT transferable evidence, and the two must never be bundled as one "Docker/Kubernetes" skill again)**, and **the LLM-engineering stack these AI roles screen hardest on: retrieval/RAG, embeddings/vector search, agentic multi-step pipelines, tool/function-calling, agent frameworks (LangChain/LlamaIndex/etc.), and eval/guardrail harnesses.** Isaac's production AI is batch multimodal calls + structured extraction + document generation; it does NOT include any of that stack.

**Core-emphasized-weak-skill rule (apply this every time — it is the fix for AI roles scoring too high).** When a posting *requires or heavily emphasizes* a weak-match skill above (most commonly RAG / agentic / tool-calling for the AI-native roles, or AWS/GCP), it does NOT stay a clean gate PASS just because the Python/React/LLM-integration core fits:
- Weak-skill is **THE central responsibility** (e.g. "build agentic systems and RAG pipelines" is responsibility #1) → gate **FAIL** via the split-role rule below: they will screen on it and he cannot cover it.
- Weak-skill is **required and emphasized but one of several** core duties → gate **STRETCH** (−10), AND cap **Technical Skills at ≤65** (a genuine gap on a screened skill is not "1-2 learnable gaps").
- Weak-skill appears only in a "bonus / nice to have" list → no gate change; it just fails to add points.
Do not let a strong core carry a role over a required skill Isaac provably lacks. The most-emphasized required skill he is missing should visibly pull the score DOWN, not sit ignored behind the parts that fit.

### 2. Experience Match (0-100)
Does work history align with what they're looking for?

| Score | Meaning |
|-------|---------|
| 80-100 | Direct experience in the same domain and role type |
| 60-79 | Related experience, transferable skills clear |
| 40-59 | Adjacent experience, would need to make the case |
| 0-39 | Unrelated experience |

**Strong:** Full-stack SaaS product engineering; production LLM/Claude API integration; multi-tenant B2B systems; end-to-end ownership of a shipped product with real enterprise customers; renewable-energy domain and ESOS compliance; financial modelling (NPV/IRR/ROI in energy interventions)
**Moderate:** Founding-engineer / early-stage generalist work (functionally already doing it but not at a startup — narrative bridge needed); Solutions Engineer / Forward Deployed Engineer at AI labs (client-facing + technical fits, but no consulting-firm badge yet); climate-tech product roles (domain overlap via SMART)
**Entry-level:** Any role requiring 6+ years of professional engineering (Isaac is ~3 years post-grad as of mid-2026 — 4- and 5-year asks are stretches, not hard excludes), formal engineering-management roles, deep ML research roles

### 3. Behavioral/Culture Fit (0-100)
Does the role and company culture match the behavioral profile?

| Score | Meaning |
|-------|---------|
| 80-100 | Culture strongly matches behavioral preferences |
| 60-79 | Mixed signals but mostly compatible |
| 40-59 | Some friction areas |
| 0-39 | Significant culture mismatch |

**Red flags to research:** Department disorganization, work dominated by maintenance over development, poor chemistry with leadership, culture mismatches. Check reviews, media coverage, LinkedIn connections, and network contacts for insider perspective.

### 4. Location & Logistics (Pass/Fail + Notes)
**Hard rule — any in-office time requires London or Leeds.** Isaac lives in Leeds and will relocate to **London**. Those are the only two cities he can be physically present in. So:
- Fully remote (no required office days): PASS wherever it is based.
- **Any hybrid or in-office requirement (even one day) → the office must be in London or Leeds.** If the required office is anywhere else (Cambridge, Manchester, Bristol, Oxford, etc.), it is a **FAIL**, exactly like relocation — "willing to relocate to London" does NOT mean willing to commute to any UK city. This is the rule the SR2 Cambridge-hybrid role should have failed on.
- Requires relocation outside London/Leeds: FAIL (deal-breaker).
- Frequent international travel: FLAG (discuss with user).
- **5-day onsite in London or Leeds is ACCEPTED.** It does not gate, does not lower the score, and is **never surfaced as a question**. Hybrid remains a mild preference, but a 5-day-onsite role in an acceptable city is applied to exactly like any other and Isaac weighs the tradeoff himself at offer stage. Do not hedge about the onsite requirement in cover-letter or form prose either. (Confirmed 2026-07-22, on the Space Executive Product Engineer role: £80-150k + equity, 5 days onsite London — kept.) The location gate is about the **city**, never the number of days in it.

### 5. Preference Alignment (0-100)
**This is a Stage-2 tiebreaker, not a primary axis.** It only sorts roles that already cleared the hireability gate and have a solid skills/experience fit. A high preference score never lifts a role Isaac cannot get or is poorly matched for. Score how well the role satisfies his preferences, and contains tasks that energize him.

| Score | Meaning |
|-------|---------|
| 80-100 | Ticks most preferences (see order below) with a clear growth path |
| 60-79 | Ticks some preferences |
| 40-59 | Few preferences met, but not a step back |
| 0-39 | Dead end or backwards step |

**Preferences, in priority order (applied only after fit):**
1. **Compensation** - salary floor is £70k, strongly prefers **£100k+**, with real equity in an early-stage company. Higher pay ranks higher. (Raised from £90k+ on 2026-07-22, evidence-led — see below.)

   **Evidence for the £100k+ figure, and why it is not aspirational.** Mining the 58 postings in Isaac's own funnel that publish a salary in the title: median top-of-range **£120k**, 25th percentile **£100k**, 75th percentile £140k, range £50k-£200k. **53 of 58 top out at £90k or above; 37 of 58 at £120k or above.** The old £90k preference therefore sat *below the 25th percentile of the roles he was already being ranked against*. His highest-scoring roles are the high-comp ones: Pharosyn Founding AI Engineer (£100-150k) scored **89**, Electric Twin (£80-160k) scored **85**, Atarus Founding SWE (£150k) scored **85**. **Calibration caveats, to keep the number defensible:** advertised top-of-range generally goes to someone more senior than three years in, so the realistic target is the lower-to-middle part of a £100-150k band, not the top; many of these are agency postings that advertise wide ranges; and a high fit score is not an offer. Isaac has no closed offer at this level yet, so this is evidence about the market, not proof of price. **Never use a job-board estimate (Adzuna and similar) as comp evidence — it is algorithmically synthesised, not an employer figure.**
   **UNKNOWN COMP IS NOT PASSING COMP. Say so explicitly, every time.** (Added 2026-07-23.) When a posting publishes no salary, the comp gate has not been *satisfied*, it has not been *applied*. A verdict of "Strong Fit [gate PASS]" on a comp-silent posting reads as though comp was checked and cleared, when nothing was checked at all. **A comp-silent role must carry `comp UNKNOWN (gate not applied)` in its verdict**, so the score is legible as fit-only and nobody later reads it as a vetted number.
   - **Scale of the blind spot, measured 2026-07-23:** of 923 hydrated roles, **664 (72%) have `salary: null`**. So on nearly three quarters of the funnel the comp gate never fires. Ten roles have ever gate-FAILED on comp, and all of them were simply unlucky enough to publish a figure.
   - **Estimates and junk are not comp evidence.** Hydration has captured values like `"£62,168 per year (estimated)"` and `"USD0-0 per YEAR"`. The first is an algorithmic job-board estimate, already banned above; the second is garbage. **Treat any value carrying "estimated"/"est."/a 0-0 range as `null`**, not as a figure. A wrong number is worse than no number, because it silently passes the gate.
   - **Resolve comp BEFORE drafting, not after.** A comp-unknown role that reaches `drafted` has already consumed a full drafting run. Where comp is unknown and cheaply checkable (the ATS page, the careers page, a duplicate listing), resolve it at selection time and skip below-floor roles before spending the effort.
   - **Same-employer cross-check, applied narrowly.** If the *same real employer* has another listing that publishes comp for what is plainly the same role, that figure is known comp. **This holds only for real employers.** For a recruitment agency, a second listing is a different end client and its comp says nothing, so never propagate comp across agency siblings.

   *Failure this prevents (2026-07-23, Konduit).* The same role was in the pipeline twice: `J0156` via Jack & Jill published **£60k-£66k** and correctly gate-FAILED at score **25**; `J0155` via Founders Factory published nothing, so the comp gate never fired, and it scored **81 "Strong Fit [gate PASS]"** on fit alone. The 81 was drafted, claimed, and was one click from being submitted. £60-66k is below the £70k **hard floor**, not merely the preference. Isaac caught it himself, on the strength of the company name sounding familiar: "how the fuck is it rated 81 in one instance and 25 in another?"

2. **Product / mission excitement** - is this something he actually wants to build? Climate/energy and genuinely useful products excite him; he is lukewarm on, e.g., luxury-lifestyle apps. This is a real signal, not noise.
3. **Founding stage, AI-core, London, equity** - early-stage (first ~5 engineers), AI/LLM as core product not a bolt-on, London-based, meaningful equity. Preferred, but secondary to fit, comp, and mission.
- *Weight lightly:* learning alongside stronger engineers after two years solo. A genuine preference, never a tiebreaker on its own.

These are the things he cares about **once a role is winnable and well-matched**. They do not determine whether he would be hired, so they are scored last and weighted least.

**Motivation filter:** Evaluate not just whether Isaac *can* do the tasks, but whether the tasks will *energize* him. Consider:
- Tasks that energize: greenfield systems design, shipping v1 to real users, LLM/agent integration, direct product ownership, translating customer conversations into features
- Tasks that drain: siloed IC work in a team of 50, extensive design-review cycles before writing code, purely maintenance work on legacy systems, management-only tracks
- Non-task factors: founder/leadership calibre, engineering density (people to learn from), autonomy vs process ratio, seriousness about AI

**Life situation alignment:** Personal constraints:
- **Security**: Currently employed, so not under acute pressure — can be selective. Salary floor is £70k (would strongly prefer £90k+) with real equity in an early-stage co.
- **Flexibility**: Willing to relocate from Leeds to London. Hybrid is preferred, but **5 days onsite in London is accepted** and never a blocker.
- **Professional development**: Wants to be around stronger engineers after two years solo; wants product/systems-design exposure at genuine early-stage scale.

### 6. Salary Benchmark (Optional)

If the salary lookup tool is configured (`salary_data.json` exists), look up the company:
```
python salary_lookup.py "<Company Name>" --json
```

If a city is known from the posting, add `--city "<City>"` to narrow results.

Present findings as:
```
### Salary Benchmark
| Metric | Value |
|--------|-------|
| [Category] index | XX.X (+/-X.X% vs baseline) |
| Overall index | XX.X (+/-X.X% vs baseline) |
```

Interpret results relative to the baseline defined in the data file's metadata. For index-based data, higher typically means above-market compensation.

If the salary tool is not configured, skip this section.

## Output Format

Present the evaluation as:

```
## Job Fit Evaluation: [Role] at [Company]

| Dimension | Score | Notes |
|-----------|-------|-------|
| Technical Skills | XX/100 | [brief note] |
| Experience Match | XX/100 | [brief note] |
| Behavioral Fit | XX/100 | [brief note] |
| Location | PASS/FAIL | [brief note] |
| Career Alignment | XX/100 | [brief note] |

**Overall Score: XX/100** (weighted average of scored dimensions)

### Verdict: [Strong Fit / Good Fit / Moderate Fit / Weak Fit / Poor Fit]

### Key Strengths for This Role
- [bullet points]

### Gaps to Address
- [bullet points]

### Recommendation
[1-2 sentences: apply/skip/apply with caveats]

### Company Research Checklist
- [ ] Checked company website (mission, values, recent news)
- [ ] Checked review sites (Glassdoor, Jobindex, etc.)
- [ ] Checked LinkedIn for team size, recent hires, connections
- [ ] Checked media for restructuring, growth, or workplace issues
- [ ] Identified network contacts who may know the team/manager
```

## Weighting

**Stage 2 fit score** (only for roles that pass the Stage-1 gate) is dominated by skills and experience, because those are what determine whether Isaac gets hired:
- Technical Skills: 45%
- Experience Match: 35%
- Behavioral Fit: 10%
- Preference Alignment: 10%

(Location is pass/fail, not weighted.)

**Then apply the gate to the fit score:**
- Gate PASS: overall = fit score, unmodified.
- Gate STRETCH: overall = fit score minus the STRETCH penalty (a winnable but real reach). The penalty is **−10** for a mild reach (a "Senior" title / ~1-year overshoot) and **−15** for a 2-year shortfall under a stated "N+ years required" floor or a required-but-not-central weak skill. Stack multiple independent stretches additively, capped at −25 total (e.g. a 5+-years floor AND a required weak skill = −15 −10, capped). The Experience/Technical caps from the gate rules apply first, so a stretched role is penalised twice: once on the capped dimension, once on the fit score — this is deliberate, it is what stops a two-year-under role sitting at 86.
- Gate FAIL: overall = min(fit score, 40) - the role is capped at Weak no matter how good the match, because he would be auto-screened.

**Ties** between roles in the same band are broken by Preference Alignment (comp first, then mission, then founding/AI/London), never the reverse.

## Thresholds
- **Strong Fit** (75+): Clears the gate cleanly with a strong skills/experience match. Definitely apply, tailor everything.
- **Good Fit** (60-74): Apply, address gaps in cover letter.
- **Moderate Fit** (45-59): Consider carefully, discuss with user. Often a STRETCH-gated role or a partial fit.
- **Weak Fit** (30-44): Probably skip. Includes gate FAILs he would likely be screened out of.
- **Poor Fit** (<30): Skip.

## Pre-Application: Call the Employer (Best Practice)

Before writing the application, consider whether the candidate should call the contact person listed in the posting. **Only call if there are substantive questions** - never call just to "be remembered."

### When to Suggest Calling
- The posting has unclear or ambiguous requirements
- It's unclear which competencies are essential vs. nice-to-have
- The role description is vague about day-to-day tasks
- There's a named contact person who invites questions

### Good Questions to Ask
- "What are the primary challenges in this role?"
- "How is time typically divided across the listed responsibilities?"
- "Which competencies are most critical for success in this position?"
- "What does success look like in the first 6-12 months?"

### Rules for the Call
- Prepare a 30-second "elevator pitch" about your background in case they ask
- The call's purpose is **gathering information**, not delivering a pitch
- Take notes - use what you learn to tailor the application
- Reference the conversation naturally in the cover letter ("After speaking with [name], I was especially drawn to...")

## Selection criterion: hireability and comp, nothing else

**The sole criterion is who is most likely to hire Isaac, and pay well.** Company size, funding stage, and whether the product is AI-native are NOT goals and must never be used as filters.

Isaac favours founding-engineer roles only because he judges his own hire probability highest there: the end-to-end, zero-to-production profile wins at small companies and gets screened out by big-company ladder hiring. That is instrumental reasoning about odds, not a preference for small companies. In his words: "I want founding because that's where I have the best chance of getting a job due to my skills, but I don't actually care too much about company size."

**Nothing is ruled out.** Big names and scale-ups are in scope. If a role is a weaker bet, rank it lower and say why. Never silently exclude it. The only status a posting gets changed to without Isaac's say-so is `expired`, and only when confirmed dead.

**Failure this prevents:** on 2026-07-20 an `/apply-batch` wave silently dropped ElevenLabs and Multiverse as "not the founding-stage signal you're after", using a hardened version of the size hypothesis as an exclusion rule. That cost two applications and contradicted Isaac's stated priority.

Strategy is breadth plus measurement: apply across the whole comp spectrum, track conversion in `job_search_tracker.csv` via `/outcome`, and let the data steer targeting once enough outcomes resolve. Treat the size-versus-odds correlation as a hypothesis under test, never as a filter.
