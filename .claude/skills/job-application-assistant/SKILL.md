---
name: job-application-assistant
description: >
  Assists with job applications: evaluating job postings, tailoring CVs, writing cover letters,
  and preparing for interviews. Triggers on keywords like: job posting, job application, CV,
  cover letter, resume, interview prep, job fit, career, application, apply, ansøgning, stilling
allowed-tools: Read, Glob, Grep, WebFetch, WebSearch, Edit, Write, AskUserQuestion
---

# Job Application Assistant

---

## Workflow

When the user provides a job posting (URL or text), follow this workflow:

### Step 1: Research & Evaluate Fit
- Fetch the job posting content (use WebFetch for URLs)
- Analyze the posting for required competencies, keywords, and priorities
- Research the company (website, LinkedIn, mission, recent news)
- Score the posting against the candidate's profile using the framework in `04-job-evaluation.md`
- Present the evaluation table and verdict
- Suggest whether the candidate should call the employer before applying (see `04-job-evaluation.md` for guidance)
- Ask the user if they want to proceed with an application

### Step 2: Tailor CV
- Read the most relevant existing CV variant from `cv/` as a starting point
- Follow the guidelines in `05-cv-templates.md`
- Create `cv/main_<company>.tex` with tailored content
- Adjust: profile statement, skills section, experience bullet emphasis, section order

### Step 3: Write Cover Letter
- Follow the writing style rules in `03-writing-style.md` (critical: no em-dashes, no cliches)
- Follow the template structure in `06-cover-letter-templates.md`
- Create `cover_letters/cover_<company>_<role>.tex`
- Ensure the letter connects specific experience to the role requirements

### Step 4: Interview Preparation
- Follow the framework in `07-interview-prep.md`
- Prepare STAR-format answers for likely questions
- Identify role-specific talking points
- Draft questions the candidate should ask the interviewer

---

## Reference Files

| File | Purpose |
|------|---------|
| `01-candidate-profile.md` | Education, experience, skills, publications, awards |
| `02-behavioral-profile.md` | Behavioral assessment, strengths, ideal environments |
| `03-writing-style.md` | Tone, structure, do's and don'ts |
| `04-job-evaluation.md` | Scoring framework for job fit |
| `05-cv-templates.md` | LaTeX CV structure and tailoring rules |
| `06-cover-letter-templates.md` | LaTeX cover letter structure and tailoring rules |
| `07-interview-prep.md` | STAR examples, tough questions, roleplay guidelines |

---

## Quick Commands

The user may also ask for individual steps without the full workflow:
- "Evaluate this job posting" - Step 1 only
- "Write a CV for [company]" - Step 2 only
- "Write a cover letter for [role] at [company]" - Step 3 only
- "Help me prepare for an interview at [company]" - Step 4 only
- "What jobs should I look for?" - Career strategy discussion using profile + evaluation framework

## Responding to a defect: fix the skill, never the output

When a process problem is found, the fix goes into `.claude/commands/*.md` or `.claude/skills/**`, not into the current chat's behaviour. A fix that lives in one conversation dies at the end of the turn and does not scale to 100+ applications.

**Never hand-edit a generated CV or answer to fix a real error.** Miscategorised sections, wrong content, factual mistakes, large blank gaps: none of these are fixed by hand. They should not have been produced, and patching one output hides the defect instead of removing it. Correct response: work out why the flow produced it, fix the skill or tooling so it cannot recur, then re-run the full flow cold. Manual edits are only for tiny tweaks Isaac explicitly approves.

Validate a skill fix by cold-running the real workflow on a fresh role with a fresh agent that reads only the skill file, so you are testing the skill rather than your own context.

**Keep rules where they belong.** `CLAUDE.md` stays small and points to the owning file. Anything specific to a step of the process goes in that step's file: selection criteria in `04-job-evaluation.md`, facts about Isaac in `01-candidate-profile.md`, prose and claim-handling in `03-writing-style.md`, CV structure in `05-cv-templates.md`, pipeline mechanics in `apply.md` / `apply-batch.md`. Do not dump cross-cutting prose into `CLAUDE.md` because it is convenient.
