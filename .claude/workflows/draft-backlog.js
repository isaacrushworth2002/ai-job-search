export const meta = {
  name: 'draft-backlog',
  description: 'Select the top-N ranked, gated, hydrated, comp-cleared, undrafted roles; draft a complete application for each; independently review; mark drafted',
  whenToUse: 'The engine behind /apply-batch. Drafts many review-ready applications at once, with an INDEPENDENT fresh-context reviewer per role (a real top-level pipeline stage, not a subagent nested inside the drafter - which is why it avoids the degraded self-review the old Agent-tool fan-out fell into).',
  phases: [
    { title: 'Select', detail: 'one agent runs tools/build_queue.py: top-N gate-pass, hydrated, comp-cleared, undrafted roles' },
    { title: 'Draft', detail: 'one agent per role: claim, tailor CV + answers, build dossier, mark drafted' },
    { title: 'Review', detail: 'a fresh skeptical reviewer per role flags each draft for the human review queue' },
  ],
}

// N comes in via args (a scalar or {n}); default 100.
let N = 100
if (typeof args === 'number') N = args
else if (typeof args === 'string' && args.trim()) { const p = parseInt(args, 10); if (!isNaN(p)) N = p }
else if (args && typeof args.n === 'number') N = args.n

phase('Select')
log(`Selecting up to ${N} gate-pass, hydrated, comp-cleared, undrafted roles.`)

const QUEUE_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['roles'],
  properties: {
    note: { type: 'string' },
    roles: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['job_id', 'company', 'title', 'detail_dir', 'rank_score', 'rank_verdict'],
        properties: {
          job_id: { type: 'string' },
          company: { type: 'string' },
          title: { type: 'string' },
          detail_dir: { type: 'string' },
          rank_score: { type: 'number' },
          rank_verdict: { type: 'string' },
          salary: { type: ['string', 'null'] },
          comp_status: { type: 'string' },
          agency_listing: { type: 'boolean' },
        },
      },
    },
  },
}

const selectPrompt = `Build the drafting queue for a batch run. cwd is the repo root.

Run exactly this (the trailing ${N} sets how many to select):
    python tools/build_queue.py ${N}

It prints a JSON array of up to ${N} role objects to STDOUT (a human summary goes to STDERR - ignore it). Each role is already filtered to:
  - status=ranked, gate PASS or STRETCH (never FAIL / loc FAIL), with POSITIVE gate evidence (never an untagged/ungated pass),
  - one live application per effective employer (agency-aware),
  - hydrated on disk (job_posting.md exists) and NOT yet drafted (no dossier.html),
  - comp floor applied: anything knowably below £70k is already dropped; each surviving role carries comp_status (ok / ok-sibling / unknown / review-fx) and its raw salary.

Return the array verbatim as {roles: [...]} matching the schema - do NOT re-order, drop, or add roles, and do NOT draft anything. If the script exits non-zero, run 'python tools/jobs.py select --top 300 --gated' yourself, apply the same on-disk filter (drop roles with no job_posting.md or an existing dossier.html), take the top ${N}, and set comp_status='unknown' on each.`

const built = await agent(selectPrompt, { label: 'select-queue', phase: 'Select', schema: QUEUE_SCHEMA })
const roles = (built && built.roles) || []

if (!roles.length) {
  log('Selection returned no roles - nothing to draft.')
  return { queue_size: 0, drafted: [], skipped: [], failed: [], note: (built && built.note) || 'empty queue' }
}

const compUnknown = roles.filter((r) => r.comp_status && r.comp_status !== 'ok' && r.comp_status !== 'ok-sibling').length
log(`Queue: ${roles.length} roles (scores ${roles[0].rank_score}..${roles[roles.length - 1].rank_score}); ${compUnknown} with unresolved comp. Drafting at up to 6 concurrent.`)

const DRAFT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['job_id', 'company', 'outcome'],
  properties: {
    job_id: { type: 'string' },
    company: { type: 'string' },
    role: { type: 'string' },
    outcome: { type: 'string', enum: ['drafted', 'skipped', 'failed'] },
    reason: { type: 'string' },
    coverage: { type: 'string' },
    cv_path: { type: 'string' },
    dossier_path: { type: 'string' },
    form_artifacts: { type: 'string' },
    honest_gaps: { type: 'array', items: { type: 'string' } },
    needs_isaac_input: { type: 'array', items: { type: 'string' } },
    probe_questions: { type: 'array', items: { type: 'string' } },
    one_line_verdict: { type: 'string' },
  },
}

const REVIEW_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['job_id', 'confidence', 'person_check_pass'],
  properties: {
    job_id: { type: 'string' },
    confidence: { type: 'string', enum: ['high', 'medium', 'low'] },
    person_check_pass: { type: 'boolean' },
    say_aloud_pass: { type: 'boolean' },
    defensibility_pass: { type: 'boolean' },
    red_flags: { type: 'array', items: { type: 'string' } },
  },
}

function draftPrompt(r) {
  const compNote = (r.comp_status && r.comp_status !== 'ok' && r.comp_status !== 'ok-sibling')
    ? `\n  comp:         UNRESOLVED (comp_status=${r.comp_status}, salary=${r.salary || 'none published'}). It passed the £70k floor only because no disqualifying figure exists, NOT because pay was vetted. Add one line to needs_isaac_input noting comp was never confirmed.`
    : `\n  comp:         ${r.comp_status} (${r.salary || 'n/a'})`
  return `You are drafting ONE complete, review-ready job application, running as one agent in a parallel batch. Work in the repo at its current working directory.

You have NO subagent, reviewer, or Task-spawning tools, and you do not need any. NEVER call ToolSearch and never try to spawn a reviewer - an independent reviewer runs as a later workflow stage. Searching for tools you do not have is pure wasted spend.

ROLE:
  job_id:       ${r.job_id}
  company:      ${r.company}
  title:        ${r.title}
  detail_dir:   ${r.detail_dir}
  rank_score:   ${r.rank_score}
  rank_verdict: ${r.rank_verdict}${compNote}

PROCEDURE - follow it exactly. Context economy is as important as correctness: everything you read stays in your context and is re-charged on EVERY later turn, so a needless read or an extra compile is paid for many times over. The whole point of this procedure is to keep you to ~15 tool calls, not ~40.

1. CLAIM FIRST - the VERY FIRST tool call, before reading ANY file:
     python tools/jobs.py claim ${r.job_id} --by "workflow-drafter"
   - claimed true  -> you own it, continue.
   - claimed false -> another run owns it. STOP AND RETURN IMMEDIATELY: {job_id, company, outcome:"skipped", reason:"claim lost"}. Do NOT read anything. Work on a role you do not own is thrown away.

2. READ THESE (once each, never twice) - the full authoritative rule files, so output quality is unchanged:
     - ${r.detail_dir}job_posting.md and ${r.detail_dir}hydration.json   (the role + the form)
     - .claude/commands/apply-batch.md                                    (Step 2 is the per-role procedure; it is the authority)
     - .claude/skills/job-application-assistant/01-candidate-profile.md   (the evidence bank + SETTLED HARD GAPS)
     - .claude/skills/job-application-assistant/03-writing-style.md        (register, person-check, defensibility rules)
     - .claude/skills/job-application-assistant/05-cv-templates.md         (CV structure & length)
   Do NOT read apply.md - apply-batch.md supersedes its procedure. Do NOT read 06-cover-letter-templates.md UNLESS the form has a cover-letter field.
   For CV structure, use cv/main_example.tex as the ONE model - do not hunt through other cv/ or cover_letters/ files for a template (that alone was ~5 wasted calls). Do not re-read a file already in your context.

3. DRAFT THE CV, requirement by requirement, per the brief. Write it in as close to ONE Write as possible; batch any fixes into single large Edits. Then fit length on the SOURCE (free, no compile):
     python tools/cv_line_budget.py cv/main_<slug>.tex
   Adjust in WHOLE ROWS until IN BAND. Iterate here freely - it does not compile.

4. FORM: decide from hydration.json what the form actually needs.
   - Draft form answers if it has questions.
   - Draft a cover letter ONLY if it has a cover-letter field (required OR optional). If there is NO cover-letter field, write NO cover letter and touch NO cover_letters/ files. If the form is genuinely unknown, set form_unknown and note it in needs_isaac_input; do NOT speculatively draft a cover letter for an unknown form.

5. COMPILE + VERIFY - ONE tool call does everything. This replaces the whole compile/check/read loop:
     python tools/cv_finalize.py cv/main_<slug>.tex [--cover cover_letters/<file>.tex]
   It compiles ONCE, runs the one-page gate, the ATS check, and greps the source for third-person refs / placeholders / dashes, and prints ONE PASS/FAIL report.
   - NEVER run lualatex or xelatex yourself. NEVER Read the compiled PDF - the layout gate inside finalize is authoritative; there is no reason to look at pixels.
   - If it reports FAIL, fix the named items in the .tex and re-run finalize ONCE. HARD CAP: 2 finalize runs. If still failing, leave outcome:"failed" with the reason.

6. Build the dossier into the SAME detail_dir (never a new slug), then mark drafted:
     python tools/build_dossier.py ...   ->  ${r.detail_dir}dossier.html
     python tools/jobs.py drafted --key ${r.job_id}
   Do NOT publish an Artifact. If any step failed and cannot be fixed, do NOT mark drafted - return outcome:"failed" with the reason.

CONSTRAINTS:
- Do NOT write to shared files (01-candidate-profile.md above all). Profile changes -> needs_isaac_input.
- Do NOT fabricate. Genuine gaps stay visible in honest_gaps; a plausibly-fillable one that is NOT a settled hard gap -> probe_questions.
- Everything you return is data for the orchestrator, not a message to a human.

Return the DRAFT_SCHEMA object. cv_path and dossier_path are repo-relative.`
}

function reviewPrompt(d, r) {
  return `You are a skeptical hiring manager doing a FRESH review of a job application another agent drafted. You did NOT see the drafting rationale. Be brutal and specific.

Application: ${d.company} - ${d.role || r.title} (job_id ${d.job_id}).
Read these files in the repo:
  - the dossier: ${d.dossier_path || (r.detail_dir + 'dossier.html')}
  - the CV source: ${d.cv_path || 'cv/main_*.tex for this company'}
  - the candidate profile: CLAUDE.md and .claude/skills/job-application-assistant/01-candidate-profile.md (this is the TRUTH about the candidate; a claim the profile supports is NOT a fabrication)

Check, and report as the schema:
1. PERSON CHECK (mechanical): grep the CV and answers for any third-person reference to the candidate - " he ", " his ", " him ", "himself", the candidate's name, "the candidate". Correct count is ZERO. person_check_pass=false if you find any; list each in red_flags.
2. SAY-IT-ALOUD / signposting: does every sentence read like a confident senior engineer speaking, not written scaffolding? say_aloud_pass accordingly.
3. DEFENSIBILITY: would any claim collapse under an interview probe? Flag absolutes/superlatives the profile's own documented gaps contradict. A claim the profile SUPPORTS is fine - do not flag documented facts as fabrications. defensibility_pass accordingly.
4. Overall: is it actually a good answer to what THIS posting asks? Set confidence and put every concrete concern the human should scrutinise before submitting into red_flags (empty if genuinely clean).

Do NOT edit any files. You only assess. Return the REVIEW_SCHEMA object.`
}

phase('Draft')
const results = await pipeline(
  roles,
  // effort:'medium' on drafting - the procedure is well-specified and largely mechanical,
  // so full reasoning effort buys little here and costs a lot across N roles. The reviewer
  // below keeps default (higher) effort: it is the quality gate and only ~4% of spend.
  (r) => agent(draftPrompt(r), { label: `draft:${r.company}`.slice(0, 40), phase: 'Draft', schema: DRAFT_SCHEMA, effort: 'medium' }),
  (draft, r) => {
    if (!draft || draft.outcome !== 'drafted') return { draft, review: null }
    return agent(reviewPrompt(draft, r), { label: `review:${draft.company}`.slice(0, 40), phase: 'Review', schema: REVIEW_SCHEMA })
      .then((review) => ({ draft, review }))
  }
)

const clean = results.filter(Boolean)
const drafted = clean.filter((x) => x.draft && x.draft.outcome === 'drafted')
const skipped = clean.filter((x) => x.draft && x.draft.outcome === 'skipped')
const failed = clean.filter((x) => x.draft && x.draft.outcome === 'failed')
const dead = clean.filter((x) => !x.draft)

log(`Done. drafted=${drafted.length} skipped=${skipped.length} failed=${failed.length} dead=${dead.length}`)

const needsScrutiny = drafted
  .filter((x) => x.review && (x.review.confidence === 'low' || !x.review.person_check_pass || x.review.defensibility_pass === false || (x.review.red_flags && x.review.red_flags.length)))
  .map((x) => ({ job_id: x.draft.job_id, company: x.draft.company, confidence: x.review.confidence, person_check_pass: x.review.person_check_pass, red_flags: x.review.red_flags || [] }))

const compByJob = Object.fromEntries(roles.map((r) => [r.job_id, r.comp_status]))

return {
  queue_size: roles.length,
  drafted: drafted.map((x) => ({ job_id: x.draft.job_id, company: x.draft.company, coverage: x.draft.coverage, verdict: x.draft.one_line_verdict, confidence: x.review ? x.review.confidence : null, comp_status: compByJob[x.draft.job_id] || 'unknown' })),
  skipped: skipped.map((x) => ({ job_id: x.draft.job_id, company: x.draft.company, reason: x.draft.reason })),
  failed: failed.map((x) => ({ job_id: x.draft.job_id, company: x.draft.company, reason: x.draft.reason })),
  dead_agents: dead.length,
  needs_scrutiny: needsScrutiny,
  comp_unresolved: drafted.filter((x) => { const c = compByJob[x.draft.job_id]; return c && c !== 'ok' && c !== 'ok-sibling' }).map((x) => x.draft.company),
  probe_questions: drafted.flatMap((x) => (x.draft.probe_questions || []).map((q) => ({ company: x.draft.company, q }))),
}
