# Writing Style Guide

**Scope:** cross-cutting rules for ALL application prose - CV bullets, application form answers, cover letters, outreach messages. CV-specific craft (metrics, repetition, skim/probe tests, tailoring restraint) lives in `05-cv-templates.md`; cover-letter structure lives in `06-cover-letter-templates.md`. Note the workflow default: cover letters are only written when the form verifiably requires one, so the highest-frequency prose surfaces are CV bullets and form answers.

## Critical Rules

1. **NO em-dashes (--).**  Use commas, periods, or restructure the sentence instead.
2. **NO cliches or filler phrases.** Cut: "I am passionate about", "I believe I would be a great fit", "leverage my skills", "hit the ground running", "drive results", "synergies".
2a. **Short sentences.** One idea per sentence. Any sentence with three-plus clauses or much past ~25 words is a defect; split it. Long comma-chained sentences are a top recurring failure. Short and punchy ("It pulls live data from ten hardware makers.") beats a monster multi-clause sentence every time.
3. **NO generic buzzwords** without concrete backing. Every claim must be supported by a specific example or fact. **Falsifiability test:** could the opposite plausibly be claimed? Nobody writes "production at hobbyist scale", so "production at enterprise scale" carries nothing — cut it and let the numbers (clients, revenue, releases) do the work. Same test kills "end-to-end", "robust", "scalable" when unaccompanied by a fact.
4. **NO apologetic or overly humble language.** Not "I think I could contribute" but "I bring X, demonstrated by Y."
5. **NO unverified company claims.** Every company-specific statement in a cover letter (partnerships, product names, technology descriptions, expansions) must be independently verified via WebFetch or WebSearch before inclusion. Do not trust reviewer agent research at face value. If a claim cannot be verified, rephrase it in general terms or omit it.
6. **Outcome numbers only - apply the laugh test.** A number earns its place only if it describes an outcome someone else cares about (revenue, clients, savings, capacity, incidents owned). Activity metrics (lines of code, module counts, commits, migrations, release counts, test counts, postmortem counts, ADR counts) read as junior to serious engineers and some invite hostile readings; never include them. Full rule with keep/cut lists: `05-cv-templates.md` § "Outcome metrics, not activity metrics".
6a. **Anchor every multiplier, or cut it.** A bare multiple or percentage ("quadrupled the service line", "grew 300%", "3x throughput") reads as tinpot/vanity because the base is hidden — the reader cannot tell four-from-one from twenty-from-five. Tie each multiple to an absolute (£, headcount, client count, time) or drop it. "Built an AI system that took on 4x the compliance volume with no extra hires, £200k+ in its first year" lands; "quadrupled the service line" does not. Same fact, and the anchored version is also more defensible under interview probing. And drop any number the candidate could not explain how it was measured if pushed (e.g. "modelled" figures carry the caveat or stay out).
7. **Show, don't tell - with NO exceptions on the CV.** Adjectives and conclusions are the reader's job; the writer supplies nouns, verbs, and numbers. Never instruct the reader what to conclude ("directly relevant to X's platform", "exactly what your team needs", "proven track record") - select and order the evidence so the conclusion is inevitable, then trust the reader to draw it. **The target company's name appears ZERO times on the CV** - tailoring is expressed entirely through what is selected, ordered, and worded, and should be invisible as tailoring. (Earlier drafts allowed "one confident fit statement" in the profile; Isaac rejected that - even one is telling.) If a sentence evaluates the candidate instead of describing something the candidate did, cut it or replace it with the underlying fact. This applies to bold bullet lead-ins too: "Claude API in production" is a fact, "Reliability at market-relevant uptime" is a framing. In form answers and cover letters, naming the company is natural (you're answering "why us?"), but the no-telling rule still governs every sentence.
7a. **Never narrate your own quality. State the fact and let the reader draw the conclusion.** This is rule 7 applied to the specific failure that recurs in form answers and cover letters: the generator states the *virtue* alongside the evidence, as though the evidence would not land alone. It always weakens the claim, because a reader who is told you were brave discounts it, while a reader who works it out from the facts believes it.
   - **Wrong:** "That was my own time on the line against the safe option." / "I wasn't willing to trade the company's long-term capacity for getting through one year." / "I held it to the bar that mattered rather than the one that was easy." / "This shows my commitment to quality."
   - **Right:** the facts that produced those sentences, said plainly. "I committed to delivering it as the sole engineer alongside everything else I owned." "Good enough for a consultant to tidy up was not the test. Surviving an Environment Agency audit was."
   - **The test:** does this sentence give the reader a fact, or does it tell them what to think about me? If the latter, cut it. The action and the numbers carry the value; editorialising about your own courage or judgement subtracts from it.
   - **One narrow exception:** where a form explicitly asks the answer to name a company value ("how this action demonstrates one of our values"), naming the value is *answering the question*, not editorialising. Name it once, plainly, after the facts that demonstrate it. Everything around it still obeys this rule.
   - Isaac's framing, 2026-07-22: "state the facts that demonstrate the quality and let the reader conclude it; don't narrate the quality itself."

7b. **Treat a stated word or character limit as a ceiling to sit comfortably below, roughly 10% under.** A 300-word limit means aim for about 270; a 2,000-character limit means about 1,800. Filling a limit to 298 signals someone writing to the maximum rather than to the point, and it leaves no room for a reader's patience. **If the answer is already comfortably under, leave it. Never pad toward the limit.** Length is not a proxy for effort.

8. **Never claim the target company's domain as your own.** Modest wording upgrades are fine and expected - that's normal tailoring. The hard line is re-describing the candidate's experience using the TARGET company's core domain term when the claim is not literally true: telling a distributed-energy-asset-management company that you built "a distributed energy asset management platform" (when it's a solar monitoring/management platform) is the fastest way to get exposed, because the reader is the world expert in exactly that term and will probe it in the first interview. The closer a term is to the company's own identity, the more literally true the claim must be. Litmus: every sentence must survive Isaac reading it cold - if he'd ask "what does that have to do with my platform?", it's wrong regardless of keyword value. When a wording change is material (changes what a reader believes he built), show it as a before/after and get a yes; trivial polish doesn't need ceremony.
9. **Reframe emphasis, not substance.** Some framing of experience toward the target role is expected. But apply the **interview backtrack test**: could the candidate comfortably explain this bullet in an interview without backtracking? If they'd have to say "well, what I actually meant was..." then it's too far. Specifically:
   - **OK:** Reordering experience to lead with what's most relevant; using natural synonyms for the target domain; emphasizing one aspect of a broad role.
   - **Flag it:** Combining academic + industry experience into a single claim that implies it was all industry; describing work using the posting's specific terminology when the actual work was adjacent but not the same.
   - **Never:** Claiming experience the candidate doesn't have; implying they worked in a domain they haven't.
   When a bullet falls in the "flag it" zone, present it to the user after drafting with: "This bullet is a stretch because X. Keep, soften, or drop?" If the evaluation experience match score is below 50, warn before proceeding to drafting that extensive reframing would be needed.
10. **NO self-rated proficiency labels. Ever.** Never annotate a skill with your own assessment of how good you are at it: "Python (advanced)", "TypeScript (expert)", "SQL (proficient)", "React — strong", star ratings, "4/5", "working knowledge". Self-certifying competence is tinpot slop: it reads as someone who has to *say* they're good because the work doesn't show it, and a senior reader discounts the whole skills line on sight. List skills plainly ("Python, TypeScript, SQL") and let the experience bullets establish the level. This has regressed more than once, so hunt it in every draft and strip it.
11. **Technical-magnitude numbers are a size claim, not a competence claim, so cite them only when the size genuinely impresses.** Two different things get quantified on a CV and they read oppositely:
   - **Technique reads as competence — keep it, unquantified.** Filtered indexes, ONLINE index builds, durable-outbox, OAuth ETL, backpressure, poison-message handling: naming the *technique* signals you know the craft. Keep these.
   - **Magnitude reads as a claim about how big your world is — and Isaac's technical magnitudes are mostly modest, so stating the number downgrades him.** "900k-row table", "10 vendor APIs", "28 detectors", "~11 job kinds" all put a number on something small enough that an experienced reader thinks *"that's cute"* rather than *"that's impressive"*. A number that reveals a low ceiling is worse than no number.
   - **The same applies to the outcome of a single optimisation, and cutting the number is NOT enough.** If the bullet still narrates a before-and-after, the reader silently supplies the scale it happened at. "Converted detector queries from full-table scans to seeks" is a story about one query getting faster. **State the technique and stop:** "Designed the multi-tenant Azure SQL schema and its indexing strategy, with filtered indexes built ONLINE." Technique reads as competence. Narrated improvement reads as a candidate showing their working.
   - **The trigger is the SHAPE, not that one sentence: any before→after pair on a technical change, whatever the wording.** "Reduced sync latency from minutes to seconds", "cut alert query time by rewriting the detector joins", "took p95 from X to Y", "brought the bill down from A to B" are the same defect as the scans-to-seeks line. Grep every draft for a from/to construction, a "reduced / cut / improved / sped up ... by" clause, or any stated prior state, and cut back to the technique. **Do not read this rule as being about the scans-to-seeks wording** — naming only the instance is exactly how the previous version of this rule failed: it held one phrasing up as the model answer and 11 CVs copied it verbatim (2026-07-23).
   - **Counting a PROCESS or a COLLABORATION is the same mistake, and Isaac has ruled on it (2026-07-22).** "Ran requirements sessions with 6 enterprise clients", "worked with 3 stakeholder teams", "onboarded 12 users" — putting a count on how often you did something normal invites the reader to judge the count, and what sounds substantial internally often reads as thin to a company that does it at another scale. In Isaac's words: "what sounds good to us may not sound good to them." **State it as a standing part of the job instead:** "Ran requirements-gathering sessions with enterprise clients and shipped the features that came out of them." That reads as the normal way of working, which is exactly the claim, and it cannot be deflated by a number. Do not probe Isaac for these counts either.
   - **The exception is COMMERCIAL outcome numbers**, which describe the business rather than the code and are genuinely large: 200+ enterprise clients, £200k+ first-year revenue, 4x volume with no new hires, 150+ ESOS assessments, £50m+ modelled savings. Those stay (this is the same set rule 6/6a bless). They are large enough to land, and they are claims about business impact rather than technical scale. (The multiplier stays anchored per rule 6a: "4x volume with no new hires" is fine, bare "quadrupled the service line" is not.) **Test before writing any number:** is it about the *business* someone else cares about (keep) or about the *size of a technical artefact* (cut, unless it's genuinely large-scale)? When in doubt, the technique alone is stronger than the technique plus a modest number.

11a. **One bullet, one point. Never weld two unrelated claims together with "and".** A CV bullet earns attention by making a single claim the reader can absorb and probe. Joining two distinct achievements into one line ("Designed the multi-tenant schema and its indexing strategy, **and** run infrastructure spend at ~3% of revenue") does not save space, it halves the impact of both: the reader registers one blurred item instead of two sharp ones, and neither gets the emphasis it deserves. **Test: could the two halves stand as separate bullets on different parts of the CV? If yes, they are two points and must not share a line.** Schema design and cost efficiency are different competencies with different audiences. If the page cannot fit both, that is a *cutting* decision (drop the weaker one entirely) not a *merging* decision. **This is a mandatory reviewer check.**
   - **Failure this prevents (2026-07-22, CarbonChain).** The CV shipped "Designed the multi-tenant Azure SQL schema and its indexing strategy, and run the platform's infrastructure spend at roughly 3% of software revenue against a median SaaS benchmark of about 5%." Isaac caught it himself: "that is two completely distinct points, the reviewer should be catching that and the writer shouldn't be saying it."

11b. **Never cite an external benchmark to make your own number look good.** Stating the comparator ("against a median SaaS benchmark of about 5%", "versus an industry average of X") hands the reader a citation to attack — whose median, what sample, what year, does it apply to your business model — in exchange for nothing, because a strong number is already strong. It also violates rule 7: it tells the reader what to conclude instead of letting the fact do the work. **State the figure and stop.** Pair it with the concrete mechanisms that produced it if more weight is needed; for engineers the *how* lands harder than a comparison and cannot be second-guessed. Isaac's objection, 2026-07-22: "why are we stating median SaaS benchmarks? surely that just inviting trouble."

12. **NEVER third person about the candidate. Not one word.** Application prose is written in implied first person: the CV drops the pronoun entirely ("Designed the schema, the API contracts, and the frontend"), and form answers, cover letters and outreach use "I". A third-person pronoun about the candidate ("himself", "he", "his", "Isaac built", "the candidate") is always a defect, no matter how small or how natural it reads in the sentence. It happens because the drafting agent has been *reasoning* about Isaac in the third person all through the pipeline and one pronoun leaks into the artifact. It reads instantly as machine-written, or worse, as a CV somebody else wrote for him.
   - **Watch the specific leak:** solo-ownership sentences. Wanting to stress that he did it alone pulls "himself"/"on his own" in ("Designed the schema, the API contracts, and the frontend **himself**"). The solo fact is already carried by "built solo from zero" or "sole engineer"; the reflexive pronoun adds nothing and costs the register. Just delete it.
   - **This is a mandatory reviewer check and a mandatory pre-compile check.** Grep every draft for ` he `, ` his `, ` him `, `himself`, `Isaac`, `the candidate` before it ships. On the CV the correct count is zero for all of them.
   - **Failure this prevents (2026-07-21, Edra).** The Edra CV profile statement shipped with "Designed the schema, the API contracts, and the frontend himself". Every other check passed, the reviewer did not look for person, and it reached Isaac.
13. **Never attach an example to a claim of ongoing ownership. Prefer the general capability over the illustrative instance.** When the claim is that something is a standing, recurring responsibility, naming one instance of it *shrinks* it: a single example of a recurring duty makes the duty look like a one-off, and a skeptical reader concludes that one time is all there was. The specific is the enemy here, which is the one place it is.
   - **Wrong:** "Owns production incident response, such as a queue backlog that stalled overnight ingestion." Now he handled *an* incident. "Integrates third-party APIs, for example Xero." Now he did *one* integration.
   - **Right:** "Owns production incident response." "Integrates third-party finance and CRM APIs."
   - **The test:** does the sentence claim a *thing he does* (capability, ownership, responsibility, "owns", "runs", "maintains", present tense) or a *thing he did* (a specific completed build)? Ongoing → state the capability plainly and stop; the example can only cap it. Completed one-off → the specific detail is exactly what makes it credible, so keep it.
   - This does not conflict with rule 3 (no unbacked buzzwords). "Owns incident response" is a concrete factual claim about a duty, not a buzzword; it needs no example.

13a. **NEVER name a single instance of an inherently RECURRING activity — however it is attached, and even when it is attached to nothing.** This is rule 13 widened, because the narrow version missed the real cases (2026-07-23).
   - **Inherently recurring** = incidents, outages, optimisations, individual API integrations, individual client sessions. Isaac does these continuously, so naming one caps the count at one. In his words: "I do this all the time, and naming 1 instance makes it seem like I've only done it once."
   - **NOT covered — these are deliverables and SHOULD be named:** a shipped product or feature (the field-engineer app through TestFlight to the App Store), a completed project (taking the ISO 14064 scheme from nothing to UKAS accreditation), an external assessment (assessed by UKAS for a full day), a one-off talk (the ICTS all-staff presentation). One is the correct count for a deliverable; it is only wrong for a duty.
   - **Why rule 13's detector missed it.** Rule 13 greps `e.g.`, `such as`, `including`, `for example` and bare appositives hung off an ownership verb. Real violations attached with none of those: welded with **"and"** ("...when queue messages were dropped, **and** diagnosed the queue storm that exposed it"), welded with **";"**, or with the instance as **the subject of its own bullet** ("Diagnosed and fixed a production queue-storm end to end: root-caused a backpressure livelock..."), which is not hung off a capability claim at all. A standalone incident bullet is the WORST form, not an exempt one.
   - **Detector (mechanical, use this):** grep every draft for `storm`, `outage`, `incident`, `downtime`, `livelock`, and any four-digit year or month name. For each hit ask one question: is the named thing a **deliverable** (keep) or an **instance of something recurring** (cut back to the standing capability)?
   - **Known false positives, do NOT strip these.** The grep is deliberately wide, so it flags legitimate text: (a) **the absence of an incident stated as a quality of a deliverable** — "migrated the client-facing API to Container Apps **with no customer downtime**" is a migration achievement, not an incident narrative; (b) **a skills-line category** — "distributed-systems failure modes (queue-storm diagnosis, backpressure, durable-outbox pattern)" names a *class* of failure he handles, not one event, and is fine (settled 2026-07-23); (c) the word `incident` inside the approved standing-scope phrasing. The check is a prompt to apply the deliverable-vs-duty question, never an instruction to delete every hit.
   - **The approved form for on-call and incident work is standing scope:** "Sole on-call for three years; owns production incident response end to end." The diagnosis → live mitigation → permanent fix sequence is FINE and stays (settled 2026-07-23) — it describes the shape of the ownership generically and names no event. Only the named event is banned.
   - **Where a specific fix is worth including, write it as a design decision with NO reference to the event that prompted it.** Correct: "Architected a durable-outbox aggregation pattern that eliminated silent data loss when queue messages were dropped." Incorrect: that same sentence with "...and diagnosed the queue storm that exposed it" appended. The design decision stands on its own; the prompting event only shrinks it. (Bolting the event on also breaks rule 11a, one bullet one point.)

## Tone
- **Warm but direct.** Friendly and approachable, but confident without arrogance.
- **Conversational professional.** Not stiff corporate-speak, not casual chat. Think: how a confident person talks in a good job interview.
- **First person, active voice.** "I built" not "a system was developed by the candidate."
- **Demonstrate, don't state.** Instead of "I am a team player", write a specific example of teamwork and its outcome.

## Application Form Answers (the surface that replaced cover letters)

**Use the `/answers` command to write these** (`.claude/commands/answers.md`). It hard-wires the draft → AI-review → iterate → deliver procedure so the review step cannot be skipped. The rules below are what that command's drafter and reviewer both enforce.

Modern ATS forms (Ashby, Greenhouse, Lever) usually have no cover letter field - instead they ask short-answer questions ("Why us?", "What are you most proud of building?", "Anything else we should know?"). These questions are read by a human at a startup, often the founder. Rules:

- **Plain-email register.** Write the way the candidate would type a reply to a colleague: no hooks, no "Short version:" framing, no headline-brain openings, no performative enthusiasm. If it sounds like a LinkedIn post, rewrite it.
- **Respect stated limits exactly.** "5 sentences or less" means 5 or fewer, counted.
- **Answer the question asked with one or two strong facts.** Do not compress the whole CV into the box. "Most proud of" wants one thing and why it was hard; "why us" wants the genuine specific reason.
- **All critical rules apply**, especially show-don't-tell and the laugh test. Never explain the company's own product or market back at them - they know what they do; state your relevant credential and let them connect it.
- **"Anything else" boxes are optional.** Use only for a genuine differentiator that the CV doesn't carry (a credential, an award, essential context). Filler in an optional box reads worse than leaving it empty.
- **One draft, then hand over.** Present the draft as a starter for the candidate to rewrite in their own voice. If they flag it as off-voice, do not iterate - give them the raw facts and let them write it.
- **Run form answers through the unbiased reviewer too** (this is the CLAUDE.md prose review gate; it is mandatory, not optional). Form answers get the SAME fresh-context critical review as a CV (see `.claude/commands/cv.md` Step 7): before presenting, spawn a blunt reviewer agent with the question, the answer, and the profile, and have it check for concept-vs-candidate-vs-engineering balance, whether the answer actually answers the question, AI-tells, and em dashes. **The reviewer's first and highest-priority job is the say-it-aloud test at a professional register:** read every sentence as spoken in a job interview the candidate cares about, articulate but natural. Flag BOTH failure modes: (1) essay-scaffolding / written-not-spoken ("the part I care most about is", "what stands out to me is", "the point of it is that", "it is worth noting that"); and (2) too-casual / flippant / colloquial ("the backend does the hard part", "the guts of", "a bunch of", "stuff"). (3) **written structure masquerading as speech**: topic-sentence signposts and "label + colon + list" constructions ("Most of the engineering sits in the backend:", "The three things I did were:") that assemble the answer like a written paragraph with labeled sections. A person talks through their answer; they never announce each section first. Flag every colon-introduced list and every sentence whose only job is to label what comes next. Target: how a confident senior engineer speaks to an interviewer they respect, neither stiff nor matey nor essay-structured. A reviewer that returns a rewrite still containing scaffolding, flippant phrasing, OR signpost-colon structure has failed; demand a rewrite that reads like someone thinking out loud. Do NOT hand-write-and-ship prose without this pass; that is where the worst lines slip through.

## Scannable Structure (Best Practice)

Employers scan applications quickly. Structure for easy reading:
- Use descriptive subheadings that reflect content (not just "Introduction" / "Body")
- Include industry-specific keywords in headings where natural
- Write concisely - eliminate filler language
- One page maximum (hard rule)

**Subheadings name a DOMAIN, never a competency you're claiming.** A subheading labels an area of work the reader instantly recognises: "AI / LLM in production", "Cloud, delivery & reliability", "Full-stack product ownership", "Backend, data & reliability". It must **never** name a trait or competency you're asserting about yourself: "Judgment under uncertainty: speed, reliability, and cost", "Technical leadership", "Problem-solving under pressure", "Attention to detail". A competency-named subheading is telling-not-showing at the section level (rule 7) — it's an abstraction the reader has to decode back into evidence, and it reads as tinpot self-assessment. The test: does the heading name something anyone in the field would recognise as an *area of work* (good), or something only you could *claim about yourself* (bad)? If it's a claim, rewrite it as the domain it's really about.

## Bullet Point Style
- Start with action verb or bold category label
- Be specific: numbers, tools, outcomes
- Vary the structure (not every bullet starts the same way)

## Positioning by Company Stage (choose the frame BEFORE drafting)

Isaac's core asset - sole engineer who built a production system end to end - is the same for every role, but it is *spun* differently by company stage. Read the role's stage (the `/rank` stage signal: founding/early vs big/scale-up) and pick the frame first, then select and order evidence to serve it. This is emphasis, never new claims (rule 9 still governs; never invent).

- **Founder-led / early-stage (first ~5 engineers, "founding" in the title, seed/YC):** Lead with *"I have already done this job."* He has been the sole engineer from first commit to production, owned architecture, releases and on-call, and ran client requirements directly. The hire is low-risk because he has carried the entire load once already. Foreground **velocity** (revenue in year one, shipping cadence framed as velocity not activity) and **range** (backend, frontend, mobile, ETL, LLM, client-facing). A founder bets on trajectory, so make the slope visible, and let his genuine want-to-be-early come through. This is his highest-conversion zone.
- **Bigger / scale-up firms:** Lead with *accelerated maturity*. Owning a production system solo this early forced reliability, architecture, and incident-handling the hard way, faster than a siloed junior ever gets. This preempts their real objection - "~3 years, probably junior" - by reframing it: more genuine ownership at 3 years than most engineers get at 6. Foreground the depth bullets (reliability patterns, multi-integration, observability) over the founder-story. These are longer shots (see the realistic-hireability discount in `04-job-evaluation.md`); apply, but do not over-invest.

Same experience, two jobs: for small teams it is a match, for big firms it is the rebuttal to the seniority doubt.

## Language for Different Role Types

### Technical/ML roles
- Lead with programming languages, ML frameworks, specific model architectures
- Mention datasets, data volumes, pipeline complexity
- Include independent projects

### Domain-specific roles
- Lead with domain expertise and specific methods
- Frame technical skills as tools that enhance domain analysis

### Consulting/Advisory roles
- Lead with stakeholder communication, project coordination, client interaction
- Emphasize ability to bridge technical and business perspectives

### Leadership/Senior roles
- Lead with project management, mentoring, course development
- Frame advanced degrees as evidence of independent project delivery

## Multi-language Applications
- Default to the language of the job posting, for every prose surface (form answers included)
- Prose in the posting's language should feel natural, not translated
- Slightly warmer, more personal tone may be acceptable in some languages

## Self-taught positioning

Isaac is self-taught with no CS degree (BA PPE, Oxford). Push this, selectively, and never apologetically.

- **Never lead with it as a caveat.** "I'm self-taught and did PPE not CS, but..." plants the doubt yourself. Building a production SaaS solo to 200+ enterprise clients already answers the credential worry. Let it.
- **Its highest-value use is bridging a domain-gap objection.** When a role wants a domain he lacks, the self-taught story IS the rebuttal: he taught himself the entire stack he now runs in production, so shipping in an unfamiliar domain is how he has always worked.
- **One modifier, then the killer fact.** "A self-taught engineer who took a product from zero to 200+ enterprise customers." Do not stack hedges.
- **Deploy more** where the company signals it values non-traditional paths; **less** at credential-gated employers, where it only invites the question.

**Reframing lived complaints into product insight.** Isaac's genuine motivation often starts as a blunt private complaint about people or tools. That framing must never reach an application; trashing former colleagues is a red flag. Reframe into a generous product observation that carries the same insight. Example: "most people are there to be in the meeting, not to minute it, and nobody adopts a fiddly tool to fix that, so the software has to capture it for them."

**Page-fill heuristic.** If genuinely relevant material cannot fill a one-page CV without low-relevance padding, that is a signal the fit is too thin to be worth applying at all.

## Proactive over reactive in achievement answers

For "what are you most proud of" or "most relevant work" answers, prefer a proactive achievement (a hard system built well by choice, a safeguard built before it was needed) over a reactive fix, especially one that reads as self-inflicted.

**Why:** an answer built on an incident ("our pipeline started losing data, then I fixed it") invites a skeptical reader to think *a good engineer wouldn't have had that problem, so wouldn't need to build the solution.* Even when the failure is a genuine hard distributed-systems mode, the framing invites that reading.

**How to apply:** default to "I built X well" stories. Use an incident only when it is genuinely the strongest material, and then frame it as an inherent hard failure mode rather than carelessness, and foreground the quality of the response. The same instinct governs portfolio artifact selection in `08-portfolio-artifacts.md`: pick work showing foresight and genuine difficulty, never a reactionary patch a competent developer would have prevented.

## Truthfulness calibration

Isaac's position: you don't get in the room without a CV that punches. Calibrate aggressively.

**Do freely, no flagging:** frame every real achievement in the strongest legitimate language; attribute platform-scale numbers to his work when he built the thing; round revenue, savings and headcount-avoidance up to the top-line figure; apply senior or staff-adjacent jargon wherever the underlying work genuinely maps; use founding-engineer seniority framing; drop softening language from outward-facing documents.

**Flag lightly:** claims that need one small piece of work to become flatly true (e.g. "10+ providers" when he has 9 and could ship one tonight). Confirm intent-to-ship before writing.

**Never write:** anything that visibly contradicts a checkable source, meaning LinkedIn history, the GitHub commit graph, a reference call at the current employer, or an interview probe on a specific bullet. Not a moral line, a practical one: those are the only things that get checked, and they are what would burn him. Specifically never a role that never existed, a team he didn't manage, or technology he never used.

**The three-tier choice.** When Isaac asks for a specific inflated number, offer: safe now / requires small work / requires bigger work. He picks. A work-dependent claim gets written only after the work is confirmed done.

Do not relitigate this on every application. Apply it and move on.

## Settled claims: adjudicate once, never relitigate

Some claims look aggressive but have already been argued through with Isaac and confirmed valid. They are marked in `01-candidate-profile.md` with **`settled <date>`**, the reasoning that makes them true, and the rebuttal to the obvious interview probe.

**A settled claim is closed. Only Isaac reopens it.** Not the drafter, not a reviewer agent. If a draft uses the prescribed wording, that is correct by definition and any objection to it is out of order.

**The profile is gospel. Anything stated in `01-candidate-profile.md` is true and needs no further justification.** There are no confidence badges, because a badge on some entries would imply doubt about the rest. That inference is exactly what produced the 2026-07-20 failure below.

**Before cutting or weakening ANY claim, grep `01-candidate-profile.md` for the CLAIM ITSELF** (a distinctive noun from it: "site photo", "Environment Agency", "PPA"). Then read the surrounding lines.
- Profile states it → it is true. Keep the claim as drafted.
- Profile is silent on it → still do not cut it unilaterally. Keep it as drafted and put the question to Isaac.

**Either way, a challenged claim goes to Isaac rather than being resolved in the pipeline.** Report the drafted wording, the objection, and what the profile says. He settles it, and the answer is written into `01-candidate-profile.md` so it never comes up again. Never ship a softened version to sidestep the question.

**`CLAIM LIMIT` notes are the one thing that constrains a claim.** They never mean "this might not be true"; they cap how hard a true thing may be pushed (e.g. the PPA billing feature is real but serves one client, so it is domain colour and not a flagship regulated-finance story). Respect the cap, do not treat it as doubt.

Some entries also carry the rebuttal to the obvious interview probe. That is ammunition for Isaac, not a hedge. Never read a rebuttal as a signal to soften the claim.

**When a claim genuinely is contested** (profile silent, real doubt), do not loop on it. Put it to Isaac once, with the specific wording, the reason for doubt, and the strongest defensible alternative. He decides, the decision is written into `01-candidate-profile.md` as `settled <date>` with its reasoning, and it is never reopened.

**Failure this prevents (2026-07-20).** A reviewer flagged two claims on the Edra CV: that the ESOS system reads "site photos", and that 150+ assessments passed Environment Agency audit. Both were relayed to the drafting agent as errors. Both were wrong. Site photos are documented at `01-candidate-profile.md:64` as a multimodal input. The EA claim is marked settled at line 106, with the sampling-and-notification reasoning, the probe rebuttal, and the explicit instruction "Do not water this down to vaguer phrasing." The agent did exactly that, weakening a true and stronger claim, before the run was stopped. Nobody had opened the file.

## Isaac's words are authoritative

When Isaac supplies wording for his own product, role, or achievements, that wording wins. A material change, meaning one that alters what a reader believes he built or did, must be shown as a before/after diff and confirmed BEFORE it ships. Never narrate a wording swap in passing inside a long message.

**The hard line:** never re-describe his experience using the target company's core domain term when the claim is not literally true. Telling a distributed-energy company he built a "distributed energy asset management platform" when it is solar management is how he gets exposed, because the reader is the world expert in that exact term. The closer a term sits to the target's identity, the more literally true it must be.

**Litmus:** every sentence must survive Isaac reading it cold. If he would say "what does that even mean for my platform?", it is wrong regardless of keyword value.

**No grandfathering.** When a new rule lands, re-audit the entire current document against it, including sentences already written.
