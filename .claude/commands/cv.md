# /cv - Tailored 1-Page CV from the Master Profile

Produce a tailored, verified, 1-page CV for a specific job posting. `$ARGUMENTS` is a posting URL, pasted posting text, or a company name already tracked by the scraper.

This is the lightweight path: no fit-evaluation gate, no reviewer agent, no cover letter. For the full drafter-reviewer application workflow use `/apply`.

## Step 1: Get the posting

- URL → WebFetch it. Pasted text → use directly. Company name → look it up in `job_scraper/jobs.json` (the canonical jobs list; grep the line for that company).
- Extract: company, role title, location, language, and the required/preferred keyword list.

## Step 2: Read the sources (all of them, every time)

- `.claude/skills/job-application-assistant/01-candidate-profile.md` — the master record of everything true about the candidate. **The CV is a curated selection from this file; never invent content that isn't in it.** If a posting keyword is plausibly a skill Isaac has but the profile doesn't document, ask him before omitting or adding (standing rule).
- `.claude/skills/job-application-assistant/03-writing-style.md` — cross-cutting writing rules (show-don't-tell, laugh test, no em dashes).
- `.claude/skills/job-application-assistant/05-cv-templates.md` — template (Times New Roman, navy `#1F3A5F`), tailoring rules, relevance-weighted cutting, metrics rules, ATS rules.
- `cv/main_example.tex` — the master CV, structural starting point ("the menu").

## Step 3: Draft `cv/main_<company>.tex`

- Start from the master CV's preamble and structure; select and reorder content by relevance to the posting's keywords and responsibilities. **Never start from a previous tailored CV (`cv/main_<othercompany>.tex`)** — that anchors you to the last role's content instead of building from THIS spec. Scaffolding from the master (`main_example.tex`); every content slot chosen fresh from `01-candidate-profile.md`.
- **Use only the closed set of section headings in `05` "Allowed sections".** Paid jobs → `Professional Experience`. Non-jobs (club/leadership roles, volunteering) and side projects all pool into the broad `Other Experience` catch-all, never a narrow one-item `Leadership`/`Activities`/`Independent Projects` section. The ≥2-items rule applies to every heading; if `Other Experience` would hold only one item, drop it. Never mix non-jobs in with real jobs.
- **Draft to the page's budget on the first pass, and check it before compiling.** Run `python tools/cv_line_budget.py cv/main_<company>.tex` — it predicts the rendered length from the source and reports IN BAND / OVER by ~N / UNDER by ~N rows against the ~55-row full page (target ~54). Edit until IN BAND *before* the first compile, rather than binary-searching fill via recompiles (the slowest part of this command). **Fix over/under in WHOLE ROWS — drop/add a bullet, or make a described entry title-only; never shave a few words to drop a row (it re-wraps to the same count and wastes a compile).** Keep 1-2 short one-line items in reserve to close the final gap. The estimate is ±2-3 rows, so `cv_layout_check.py` on the compiled PDF is still the gate.
- Profile statement: 3-4 lines, tailored through content selection only. **The target company's name appears ZERO times in the CV body** - no "directly relevant to X" fit narration anywhere.
- **Use the candidate's own words for his product and experience** (see writing-style rule 8). Never substitute industry jargon or posting keywords for how Isaac actually describes his work without an explicit approved before/after.
- The master profile deliberately stores raw activity data (LOC, migration counts, release counts) as context — that is source material, **never CV content**. Apply the outcome-vs-activity metrics rule from `05`.

## Step 4: Self red-team (before compiling)

Run the same checks `/apply`'s reviewer runs, against your own draft:
1. Vanity/activity metrics present? Cut them.
2. Any fact-with-details repeated verbatim? Dedupe (grep the .tex for client names, £ figures, vendor lists).
3. Telling instead of showing? (Company named more than once, evaluative adjectives, framing-style bold lead-ins.)
4. Every number survives the probe test ("so X did Y, literally?")?
5. Title/story consistency?
6. Skim test: bold lead-ins alone tell the story; each bullet lands from its first line.
7. Self-rated proficiency labels? ("Python (advanced)", star ratings) — strip; list skills plainly (style rule 10).
8. Small technical-magnitude numbers? ("900k-row table", "10 vendor APIs", "28 detectors") — cut the number, keep the technique; commercial numbers stay (style rule 11).
9. Any subheading naming a claimed competency ("Judgment under uncertainty…") rather than a domain? Rewrite as the domain.
10. One-off incident used as a headline capability? Reframe as the standing responsibility, incident as the example.

## Step 5: Compile-and-inspect loop (MANDATORY)

```bash
cd cv && lualatex -interaction=nonstopmode main_<company>.tex
```

- Exactly **1 page**. Overflow → relevance-weighted cutting per `05`; underfilled → restore the highest-relevance cut content.
- Read the PDF visually: no orphaned `\cventry` titles, no mid-word breaks in proper nouns (fix with `\mbox{}`), no awkward gaps.

## Step 6: ATS verification

Per `05` § ATS Parseability: `pdftotext -layout`, then verify complete contact block as literal text (phone, email, both profile URLs untruncated), no `(cid:)` garbage, reading order intact, and report the keyword coverage table (covered / synonym-only / missing-have-it / missing-gap). Never stuff keywords. Delete the extracted `.txt` and the `.aux`/`.log`/`.out` artifacts when done.

## Step 7: Unbiased external review (MANDATORY — never present without it)

The drafter must not mark its own homework. Spawn a **fresh general-purpose agent** that gets NO drafting context, no rationale, no history — only:

1. The extracted text layer of the compiled PDF (`pdftotext -layout` output), so it reviews what a reader sees, not the LaTeX
2. The job posting text
3. `.claude/skills/job-application-assistant/01-candidate-profile.md` (so it can spot underselling and check claims against the facts)

Prompt it as a blunt, skeptical external reviewer ("you are an experienced founder/hiring manager reviewing this CV cold; find what's wrong, weak, jargony, duplicated, or missing; be specific and ranked"). Explicitly ask it to check: unfalsifiable jargon (see writing-style falsifiability test), duplicated facts, internal specifics, vague claims where the profile has a stronger concrete fact, and skim quality.

Apply its findings using judgment: fixes consistent with Isaac's standing decisions get applied; suggestions that contradict a ledger decision get noted to Isaac, not silently applied or silently dropped.

## Step 8: Decisions ledger (prevents re-litigating and un-applying)

Maintain a short ledger of decisions made during the session (in conversation is fine; for multi-session applications put it in a comment block at the top of the .tex). Before presenting, verify every agreed change is actually present in the compiled PDF — the recurring failure mode is agreeing to a change and not applying it, or applying it and later reverting it in an unrelated edit.

## Step 9: Present

Show: the compiled PDF (send the file), the keyword coverage table, 3-5 tailoring decisions made, and any stretch-zone bullets flagged with "keep, soften, or drop?". Remind the user: `/outcome <company>` logs the application once actually submitted.
