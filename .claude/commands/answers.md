# /answers - Write Application Form Question Answers (draft, review, deliver)

Produce polished answers to the free-text questions on a job application form (Ashby/Greenhouse/Lever "Why us?", "What are you most proud of building?", "Anything else?", etc.). `$ARGUMENTS` is the company/role plus the question(s), or a posting URL/company name to look up.

This is the modern replacement for cover letters in most applications (see `/apply`: cover letters are default-skip). The output is copy-paste-ready answers, delivered in an artifact.

**Non-negotiable:** every answer is drafted, then reviewed by a fresh AI reviewer, then iterated, BEFORE it is shown to the user. This is the CLAUDE.md prose review gate. Skipping the review, or hand-editing an answer afterwards without re-reviewing that exact text, is the single most common failure this command exists to prevent. If you find yourself about to paste an answer to the user without a review of that exact text, STOP.

---

## Step 1: Get the questions and the context

- Identify the exact question(s) and any stated limits ("5 sentences max", word count). Respect limits exactly.
- Get company/role context: URL → WebFetch; company name → `job_scraper/jobs.json` (grep the line for that company; follow its `detail_dir` for the full posting if hydrated). Note what the company actually does and the register they use (startup-casual vs corporate).
- Load the source files:
  - `.claude/skills/job-application-assistant/01-candidate-profile.md` (the candidate facts, including the canonical descriptions of the candidate's products and experience)
  - `.claude/skills/job-application-assistant/03-writing-style.md` (the rules the answer must obey AND the reviewer must enforce)
- **Reuse prior answers (do this):** read every `documents/applications/*/form_answers.md`. Many questions recur across applications ("why us", "what are you most proud of building", "anything else"). If a past application answered a similar question, **start from the best prior answer and adapt it** to this company, rather than from a blank page, a previously-shipped answer that landed is a stronger base. Strip any company-specific detail from the old answer that does not apply here, and re-run the full review gate on the adapted text (a reused answer is still drafted-then-reviewed, never pasted as-is).

## Step 2: Get the candidate's GENUINE motivation (do not fabricate)

For any "why this company" / "why this role" question, **ask the user for their real reason in one line before drafting.** Do not invent a motivation that sounds good. A fabricated "why" is the most common way these answers ring false. If the user already stated it in conversation, use that; otherwise ask.

## Step 2.5: Allocate the evidence across the questions (multi-question forms)

When a form has **more than one** free-text question, plan the answer set as a whole BEFORE drafting any single answer. The failure this prevents: every answer reaching into the same well, so the set reads as machine-generated even when each answer is individually fine. It is not only reusing a number ("£200k") twice — it is two answers **telling the same story with different numbers**.

Do this explicitly:
1. **List the evidence anchors AND the narrative shapes** the candidate can draw on. Anchors are the headline facts (e.g. "200+ enterprise clients", "£200k compliance system"). Shapes are the *kinds of story* (e.g. multi-party platform, audit-side credibility, commercial ownership, applied-AI-in-production, integration-heavy delivery). Repetition of a shape is as damaging as repetition of a number.
2. **Assign each anchor and each shape to the single question it lands best in.** One question owns the multi-party platform story; another owns applied-AI-in-production; another owns the commercial ownership. 
3. **Each answer leads with its assigned anchor and its own narrative.** A shared fact may appear in a second answer **only if that answer genuinely needs it** to make its point — not as a default reach for the strongest material. If you catch yourself opening two answers the same way, the allocation has failed; redo it.

Keep this allocation in mind through drafting and hand it to the Step 5.5 set reviewer.

## Step 3: Draft (obeying the style guide)

Draft each answer against `03-writing-style.md`. Before you even run the reviewer, self-check against the known failure modes so the reviewer starts from something decent:
- **Answer the actual question.** "Most proud of" wants pride the reader can *feel*, not a feature list with pride asserted at the end. "Why us" wants a genuine, connected reason, not a list of facts about yourself.
- **Prefer a proactive achievement over a reactive fix, especially for "proud of / most relevant".** A story about fixing a problem — above all one that reads as self-inflicted ("our pipeline started silently losing data, then I fixed it") — lands badly: a skeptical reader thinks *"a good engineer wouldn't have had that problem in the first place, so wouldn't have needed the fix."* Lead instead with something built well by deliberate choice: a hard system shipped, a proactive safeguard built before it was needed, a capability delivered. Only use an incident if it is genuinely the strongest material, and then frame it as (a) an inherent/hard failure mode, not carelessness, and (b) the quality of the response — never as a defect you caused and then cleaned up.
- **Show, don't tell.** No "the point of it is that", no telling the reader what to conclude.
- **Say-it-aloud, professional register.** Natural but not chatty; no signpost-plus-colon structure ("Most of the engineering sits in the backend:"); no flippancy ("the backend does the hard part"); no essay scaffolding.
- **Short sentences, one idea each.** This is a top failure mode. Any sentence with three or more clauses, or running much past ~25 words, gets broken up. Read for a monster sentence and split it. A punchy short sentence ("It pulls live data from ten hardware makers.") beats a comma-chained paragraph-sentence every time.
- **Every claim defensible under interview probing.** Avoid absolutes ("never", "always", "without ever", "zero X") that the candidate's own documented history would contradict. The honest, specific version is almost always stronger and safer than a flattering superlative.
- **Cross-domain analogy hedging.** When an answer reasons from a domain the candidate knows into one he has explicitly disclaimed ("I haven't worked in insurance"), frame the analogy as a **hypothesis to test, not a conclusion**. "I'd want to check whether the same cause sits under a twelve-week cycle" — NOT "I'd expect it has the same cause." Overconfident pattern-matching into an unknown industry is a tell, and it undercuts the very humility the disclaimer was meant to earn. The disclaimer and a confident cross-domain prediction in the same answer read as contradictory; the hedge resolves it.
- **Use the candidate's own words** for his product/experience; no keyword-optimised jargon swaps.
- **No em dashes.** Ever.
- Lead with substance; cut throat-clearing openers ("It's used by", "The tricky part was").

## Step 4: Review — the three-axis test (mandatory, top model)

Spawn a fresh reviewer (**Agent tool**, `model: "opus"`; never the default tier). Give it three things: the **question**, the current **answer**, and the candidate's **real context from the profile** including genuine limitations (so it can catch flattering-but-false claims; a sanitised fact-list blinds it to the worst problems). Its job is **critique only** — it never writes the final answer.

The reviewer judges on **exactly three axes** (these are generalist and apply to any question for any candidate; do NOT hard-code answer-specific or company-specific judgments into the reviewer):

1. **Answers the question.** Does it actually answer what was asked, and does the point land? (For "most proud of", the pride is *felt*, not asserted with filler. For "why us", the reason is genuine and connected, not a list of facts about the candidate.)
2. **As strong as it could be.** Given everything about this candidate and this job, is this the STRONGEST answer available? Two parts: **(a) best material** — is it using the most relevant, impressive material, or has it settled for a weaker angle? **(b) subtraction** — does every sentence earn its place? Would CUTTING something make the answer stronger and more on-point? Great answers are as much about what is left out; flag anything that dilutes, wanders, or is not actually relevant to the question.
3. **Well written.** Professional but natural tone, short sentences, no signposting, no filler, no cringe (enforces `03-writing-style.md`).

**Calibrate to SHIP, not perfection.** The reviewer returns `shipIt = true` unless there is a real, material failure on one of the three axes, and lists at most 2-3 flags even when shipping. A brutal "find everything" reviewer never terminates (it will always invent one more nit), so the bar is "good enough to send", not "flawless".

## Step 5: The revise loop (writer owns the answer; bounded; internal)

Loop up to **3 passes**, entirely before the user sees anything:
- Reviewer ships with **no** flags → done.
- Reviewer ships **but lists flags** → do one final pass to clear them, then ship (nits never reach the user).
- Reviewer does not ship → revise, then re-review.

The reviser **owns the answer**. Apply the flags that genuinely improve it, and **DECLINE any** that would hurt it or pull it off the point. Never blindly apply every flag; a reviser who obeys every critique will chase the answer off a cliff (e.g. over-developing a minor detail the reviewer poked). Never paste reviewer-authored *prose* as the answer — reviewer critique is sharp but its writing is often worse (long comma-chained sentences). If after 3 passes it still is not landing, surface it honestly with the open concern named.

**This whole loop can be run as a workflow** (draft agent → opus reviewer on the three axes → writer agent, looping to a ship verdict), so it converges internally and cheaply without manual cycles. Keep the reviewer prompt generalist and feed candidate facts from the profile; never bake a specific answer's judgment (e.g. "cut the X sentence") into the reusable loop.

## Step 5.5: Set review — read all the answers together (multi-question forms)

The per-answer reviewer in Step 4 is fresh-context and sees **one** answer at a time, so it is structurally blind to problems that only exist *across* the set. Those are exactly the problems a human reader hits going through the form top to bottom. After the individual answers have all shipped, run **one** final reviewer (Agent tool, `model: "opus"`) given **all the questions AND all the answers together**. It checks two things the single-answer pass cannot:

1. **Repetition of anchors and story-shapes.** Flag any headline fact OR narrative shape (multi-party platform, audit-side credibility, commercial ownership, applied-AI-in-production) that appears in more than one answer. **Before demanding a cut, check whether the second use is load-bearing** — a recurring fact is acceptable when two questions genuinely both need it. Give it the questions, not just the answers, so it can judge whether the repeat earns its place. Do not strip a fact an answer actually depends on just because it appeared earlier; strip only the repeats that are a lazy reach for the strongest material.
2. **Intra-application consistency.** A confident headline claim in one answer must not contradict an honesty beat in another. If one answer opens "I have already done this job" and another admits "I have never led a team", reconcile the seam ("I have done most of this job already") so a reader going through all the answers doesn't catch the contradiction. This check can only exist at set level — it is why this step is here.

Fix what the set reviewer surfaces (respecting the Step 5 rule: apply what genuinely improves the set, decline what would hurt an individual answer), re-check the set once if anything material changed, then proceed.

## Step 6: Write to the source of truth, THEN rebuild the dossier, THEN deliver

**The answers have exactly one home: `documents/applications/<company>_<role>/form_answers.json`.** Everything else that shows an answer is *derived* from it and must be regenerated, never hand-written in parallel. Do these three in order; skipping step 2 is the failure this section exists to prevent.

1. **Write the source.** Save the final answers to `form_answers.json` (the machine-readable source the dossier reads) and `form_answers.md` (the human-readable mirror). Both, always.
2. **Rebuild the dossier.** If `dossier.html` exists for this application, regenerate it — it embeds a copy of the answers and goes stale the instant the source changes:
   ```
   python tools/build_dossier.py --out documents/applications/<dir>/dossier.html \
     --company "<C>" --role "<R>" --location "<L>" --url "<apply url>" \
     --posting documents/applications/<dir>/job_posting.md \
     --cv-pdf cv/main_<company>.pdf \
     --fields documents/applications/<dir>/form_fields.json \
     --questions documents/applications/<dir>/form_answers.json
   ```
   Then verify: grep the regenerated dossier for a distinctive phrase from the NEW text (expect a hit) and one from the OLD text (expect zero). A redraft that leaves the dossier stale has shipped two contradicting versions of the same application.
3. **Deliver.** Point the user at the dossier as the canonical application. Publish a copy-paste artifact (one Copy button per answer) only as a convenience surface **rendered from the same `form_answers.json` content you just wrote** — never as a separately-authored document, and never as the place an edit lands first. Redeploy the same artifact URL on any later edit. Tell the user: read each once in your own voice; these are drafts to finish, not gospel.

**The rule, stated once:** an edit always lands in `form_answers.json` and flows outward. If you ever find yourself typing an improved answer directly into an artifact, a chat message, or the dossier, STOP: write it to the source and re-derive. Hand-editing a derived file is silently discarded by the next rebuild, and hand-editing *only* the derived file leaves the real application unchanged.

## Step 7: Capture voice (optional, if the user blesses an answer)

If the user approves an answer with little or no change, that is a gold voice sample. Nothing to store mechanically, but note in conversation which answers landed first-time, so the pattern informs the next application's drafts.
