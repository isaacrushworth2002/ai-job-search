# Drafter brief (compact) — read THIS, not the big rulebooks

This file exists to save tokens. It distils the drafting rules from `CLAUDE.md`,
`apply.md`, `apply-batch.md`, `03-writing-style.md` and `05-cv-templates.md` into
one place, so a batch drafter reads ONE rules file instead of six. If something
here is unclear, the long files remain authoritative — but do not read them in a
batch run unless genuinely stuck; every extra read is re-charged on every later
turn.

You still MUST read `01-candidate-profile.md` — that is the evidence bank (the
truth about the candidate) and cannot be compressed into this brief.

## The spine: requirement-by-requirement coverage
1. Extract the posting's requirement checklist (required + bonus + any "must show").
2. For EACH requirement, put the candidate's strongest REAL evidence from
   `01-candidate-profile.md`, mined hard. Under-selling documented experience is a
   failure, same as fabricating.
3. A genuine gap stays a VISIBLE gap. Never keyword-stuff, never invent. Name real
   gaps honestly (in the cover letter, at most one, framed forward).

## SETTLED HARD GAPS — firm zeros. Never claim depth, never "probe", never stuff:
- Agentic / RAG / eval LLM stack
- Real / at-scale PostgreSQL (it is ORM-level only; all at-scale DB work is SQL Server)
- AWS / GCP (Azure only)
- Audio / video processing
- ML / matching / recommendation / ranking systems
Leaving any of these as a visible gap is CORRECT, not a defect.

## Voice / register (this is where reviews fail most)
- CV is IMPLIED FIRST PERSON: no pronoun at all. Zero third-person references to
  the candidate — no "he/his/him/himself", no the candidate's name in body, no
  "the candidate". Cover letters and form answers use "I".
- Say-it-aloud test at a professional register: every sentence should read like a
  confident senior engineer speaking to an interviewer they respect.
- BANNED essay-scaffolding: "the part I care most about is", "what stands out is",
  "the thing I'm proudest of is", "The part I would want to start on is". Say the
  thing directly instead.
- BANNED signposting: topic-sentence labels and "label + colon + list"
  constructions ("Most of the work is the ingestion side: …"). Talk through it.
- No em-dashes or en-dashes anywhere. No "—", "–", or " -- ".
- No flippancy / slang ("the guts of", "a bunch of", "stuff").

## Claim discipline (defensibility)
- Every claim must survive an interview probe. No absolutes the candidate's own
  history contradicts ("never", "zero X", "without ever").
- No example hung off an ONGOING-ownership claim (a single instance makes a
  recurring duty look like a one-off — state the capability plainly and stop).
- No named single instance of a RECURRING activity (one incident/outage/optimisation
  as a named event). The approved incident form: "Sole on-call for three years;
  owns production incident response end to end."
- No narrated before-and-after on one change ("full-table scans to seeks",
  "reduced X to Y"). State the technique and stop.
- Anchor every multiplier to its basis. Outcome metrics only.
- Named-client rule (check across the WHOLE application, CV + letter together):
  name a client OR give that client's confidential figure, never both. A
  superlative that resolves to one company IS naming them.

## CV structure & length
- Use `cv/main_example.tex` as the ONE structural template. Do NOT read other CVs.
- Company name appears ZERO times in the CV body.
- Name **Claude Code** explicitly wherever agentic-coding / AI-dev-tooling is mentioned.
- ONE page, always. Fit length on the SOURCE first (see finalize flow) — do not
  draft to an unknown length and recompile to fit.

## Cover letter — only when the form actually has one
- Draft a cover letter ONLY if `hydration.json` confirms a cover-letter field
  (required OR optional). If the form has no cover-letter field, write NO cover
  letter and read NO cover-letter files.
- When you do: read ONE existing `cover_letters/cover_*.tex` as the structural
  model, ~300 words, plain register, one gap max, forward close.

## Compile + verify — ONE tool, ONE compile
- Fit length first (free, no compile): `python tools/cv_line_budget.py cv/main_<slug>.tex`.
  Adjust in WHOLE ROWS (drop/add bullets; title-only entries) until IN BAND.
- Then run the single finalize tool, which compiles ONCE and runs every gate:
  `python tools/cv_finalize.py cv/main_<slug>.tex [--cover cover_letters/<file>.tex]`
- NEVER run lualatex/xelatex directly. NEVER read the compiled PDF (the layout
  gate inside finalize is authoritative — there is no reason to see pixels).
- If finalize reports FAIL, fix the named item in the .tex and re-run finalize
  ONCE. Hard cap: 2 finalize runs.

## Honesty
Never fabricate. Gaps stay visible. Only draft from a real stored posting, never a
bare title.
