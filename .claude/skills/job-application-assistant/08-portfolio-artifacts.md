# Portfolio Artifacts

Some postings (especially AI-native and high-bar companies) explicitly ask candidates to "showcase solving hard problems with artifacts such as past projects, designs, or GitHub contributions." This file governs how to handle that ask for Isaac. Referenced by `/apply` and `/apply-batch` when a posting requires an artifact.

## What a portfolio artifact actually is

Not a designer's portfolio site. For an engineer it is **any evidence that the problem-solving is real, not just well-described on a CV.** The employer is de-risking "can this person actually build and think." In descending order of what counts:
- A GitHub with real projects (their gold standard).
- A deployed side project with a clickable URL.
- A **technical write-up / design doc / blog post** walking through one hard problem and how it was solved (cheapest to produce, shows thinking).
- A Loom walkthrough or architecture diagram.

**One** of these clears the bar. It is not a big polished body of work. And it is a **one-time reusable asset**: write it / deploy it once, link it on every application that asks. It is never per-application work.

## Isaac's constraint and the honest line

His production work (SMART) is private/commercial and his GitHub is deliberately thin (see `01-candidate-profile.md`). The honest move is NOT "artifacts available under NDA later", that reads as a cop-out and hands the advantage to candidates who show something. Instead:
- Lead with what he CAN share: his own side project (the AI habit-tracker, not commercial IP), and a **redacted write-up** of a hard problem.
- Keep "the production codebase is proprietary" as a footnote, not the whole answer.
- He also has a **demo-mode** subsystem built into SMART (mirrors real data into a demo client), so a short redacted walkthrough is possible without exposing client data.

## Which work to turn into an artifact (selection criterion)

**Pick something that shows foresight and genuine difficulty, NOT a reactionary fix a competent developer would have prevented.** An incident-driven patch ("we broke prod, here's how I fixed it") reads junior, it implies an avoidable, self-inflicted problem. The artifact must make a strong engineer think "that's a genuinely hard problem, well reasoned," not "why didn't they do it right the first time."

Favour: novel/non-obvious design decisions, real algorithmic or distributed-systems difficulty, trade-offs a thoughtful engineer would weigh. Avoid: hindsight fixes, own-goal cleanups.

Always work from a **redacted copy**: add stand-alone context (an outside reader lacks the internal `CONTEXT.md` glossary), strip client names, internal codenames, proprietary schema and business specifics. Share the general engineering reasoning (not secret); never the commercially sensitive detail. Respect your employer's confidentiality.

## Prepared artifacts (ready to use)

- **Primary (general engineering):** the vehicle-routing / trip-planner engine, a redacted stand-alone case study at `portfolio/route-optimisation-engine.md`. Drawn from ADRs 0006 (bounded context) + 0007 (VRP modelling) + 0013 (travel-time cache). Hard (NP-hard VRP, OR-Tools), foresight-driven, zero commercial sensitivity. Isaac must host it (gist / site / Notion) and then the CV links it instead of "available on request".
- **AI-role-specific:** ADR-0016 (AI report review) shows responsible-LLM-deployment judgement (advisory not auto-transition; calibration awareness). Use for LLM-heavy roles that want to see AI-integration judgement. Redact the same way before sharing.
- **Consumer-facing:** the AI habit-tracker (React Native, LLM vision) is his own, non-sensitive, and closest to consumer/product roles. Deploy or demo it for those.

The 31 source ADRs live at `C:/Code/Solar-API/docs/adr/`. Ruled out: ADR-0018 durable-outbox (it is the queue-storm patch, reads reactionary).

## In the CV

When a role wants artifacts and a public link exists, put the link on the CV's hard-problem bullet. If not yet hosted, use "write-up available on request" as an honest interim and flag to Isaac to host it. Never claim an artifact that does not exist.
