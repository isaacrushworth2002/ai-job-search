# /cheatsheet - Single-Screen Interview Cheat Sheet

Builds a **zero-scroll, second-monitor reference** the user glances at *during* a live interview, plus the **study-gap list** they work through beforehand.

`/interview` produces a prep pack — a document you read in advance. `/cheatsheet` produces the glance layer — what you look at mid-answer when you have lost your thread and two seconds to find the next thing to say. They are different artifacts with different failure modes, and a good prep pack makes a terrible cheat sheet.

**The defining constraint: under interview pressure the user does not read, they glance.** Anything that requires reading is not on the sheet. A sheet that is comprehensive and unusable scores zero.

Follow these steps **in order**.

---

## Step 0: Parse Input

`$ARGUMENTS` may contain a company name and optionally a stage or topic, e.g. `/cheatsheet complimind technical` or `/cheatsheet acme system-design`.

Resolve the application:
1. `documents/applications/<company>_<role>/job_posting.md` — the real posting. **Always read it.**
2. `python tools/jobs.py get <job_id>` if the folder is thin.
3. **Match loosely on the company name.** Folder names are source-derived and often mis-spelled relative to how the user says it (`complimind` vs "ComplyMind"). Search on a stem — `ls documents/applications | grep -i <stem>` — before concluding the application is untracked.

Then establish, from the user in one message (do not interrogate across several turns):
- **Stage** and **date/time** — and if the interview is imminent, say so and cut straight to Step 4.
- **What they were told it covers.** "A technical interview about designing an AI chatbot" is the single highest-value input on this page. It determines everything below.

---

## Step 1: Predict the airtime — the step that decides whether this works

Write down, explicitly, the **three most likely deep-dive topics**, ranked, with a one-line reason each. Do this before opening the template.

Then allocate space **in proportion to predicted airtime**:

| Predicted share of the interview | Share of the sheet |
|---|---|
| The most likely deep-dive topic | **25–40%** — a whole column, minimum |
| Second and third topics | one column between them |
| Framing, opening, clarifying questions | one column |
| Evidence, evaluation, questions to ask | one column |

**Why this rule exists (2026-07-28, ComplyMind round 2).** The stated topic was "designing an AI chatbot". The sheet gave equal weight to framing, data model, retrieval, evals, guardrails, agentic patterns and NHS compliance context. The interview was **almost entirely about RAG, vector databases and embeddings** — one fifth of the sheet, one column, covered at a glance-level depth that assumed knowledge the user did not yet have. The user's verdict: *"with about 1 hour more prep on that it would have gone about 10x better."*

The lesson is not "include more". It is: **name the likely deep dive, then let it dominate.** Breadth on a cheat sheet is a way of avoiding the call, and avoiding the call is what cost that interview.

When the stated topic implies a standard architecture (an "AI chatbot" implies retrieval; a "data pipeline" implies ingestion and idempotency; a "payments system" implies consistency and reconciliation), the standard architecture **is** the deep dive. Say so out loud in your prediction rather than hedging across the whole design space.

---

## Step 2: Deliver the study-gap list FIRST, before building anything

Emit, in chat, before the sheet exists:

> **Study before this interview, in priority order:** 1. … 2. … 3. …
> Topic 1 is worth roughly N hours and is the likeliest thing to decide the outcome.

Rank by **likelihood of being asked × current weakness**, reading weakness from `01-candidate-profile.md` and the profile's known gaps. Be blunt about the gap: "you can explain what an embedding is, but not why hybrid search exists, and that is a two-minute answer that will come up."

If time before the interview allows, offer to build the study material there and then. **This offer is the highest-value output of the whole command** — a sheet cannot install understanding, and the user's own diagnosis of the failed round was a study gap, not a layout gap.

If the interview is minutes away, say plainly that there is no time to close the gap, name the one thing to skim, and move to Step 4.

---

## Step 3: Gather the content

Read once, do not re-read later:
- `job_posting.md` — the stack, the domain, the words they use for things
- `.claude/skills/job-application-assistant/01-candidate-profile.md` — the evidence bank
- `07-interview-prep.md` — STAR examples, questions to ask
- `documents/applications/<company>_<role>/outcome.md` if it exists — earlier stages

For a technical design interview, four card types always earn their place:
1. **An ordered spine** — what to do first, second, third. Numbered.
2. **Clarifying questions** — six at most, question only, no explanation.
3. **A verbatim script** for stating assumptions and moving on. Written to be *said*, not read.
4. **A terminology table** — "say the words right". One line per term, in plain language. This is what stops a competent engineer sounding like they skimmed a blog that morning, and it is the card the user most often needs.

Plus, always: an **if you freeze** card, the candidate's **own evidence** mapped onto this exact problem, and **questions to ask them**.

---

## Step 4: Build it — the density budget is a hard limit

Copy `.claude/skills/job-application-assistant/cheatsheet-template.html` to `documents/interviews/<company>_<stage>_<topic>.html` and fill it in.

**Hard caps. Exceeding any of these has produced an unusable sheet every time:**

| Element | Cap |
|---|---|
| Columns (zones) | 4 |
| Cards per column | 5 — a 6th only where the column would otherwise waste >250px |
| Bullets per card | 6 |
| Rendered lines per bullet | 2 |
| Body font | **≥18px** — floor, not a target |

Numbered zones run **left to right in the order the user will need them**: open → structure → deep dive → prove it. The numbers and the header chips are the spine; they are how the user finds the right column without reading four headings.

Sizing by monitor:

| Monitor | Columns | Body font |
|---|---|---|
| 3440×1440 ultrawide | 4 | 19px |
| 2560×1440 | 3 | 19px |
| 1920×1080 | 3 | 18px |

Write for the ear, not the page. Every line the user might say aloud must survive the say-it-aloud test in `CLAUDE.md`: no essay scaffolding, no flippancy, no signposting. A cheat-sheet line that cannot be spoken as written is dead weight.

---

## Step 5: Verify the fit by measurement — never by eye

**Mandatory. "Looks fine" is not verification.** Every version of this sheet that was eyeballed either overflowed and clipped content or wasted a third of the screen.

```
mcp__Claude_Browser__preview_start   {url: "file:///<abs path>"}
mcp__Claude_Browser__resize_window   {width: 3440, height: 1440}
mcp__Claude_Browser__javascript_tool {text: "JSON.stringify([...document.querySelectorAll('.col')].map((c,i)=>({col:i+1,slack:Math.round(c.getBoundingClientRect().bottom-c.lastElementChild.getBoundingClientRect().bottom)})))"}
```

Read `slack` per column — the unused pixels below the last card:

- **Negative** → content is clipped and invisible. Cut a bullet and re-measure. Never ship negative.
- **> 250px** → wasted screen. Raise the font first, then add a card. Re-measure.
- **20–200px** → ship it.

Two traps, both hit repeatedly:
- **`resize_window` resets on reload.** After every `location.reload()` the viewport can come back as 0×0, and every measurement is then garbage. If `innerWidth` is 0, re-issue `resize_window` and measure again. Always include `vp:[innerWidth,innerHeight]` in the JSON you return so you can see this.
- **`scrollHeight` lies on a flex column with `overflow:hidden`** — it reports equal to `clientHeight` regardless of overflow. Measure the last child's `getBoundingClientRect().bottom` against the column's, as above.

Iterate font size and content until every column is in range. Expect two or three passes; that is normal and fast.

---

## Step 6: Deliver

Open it locally — `start "" "<abs path>"` on Windows — and tell the user: **F11 for fullscreen, drag to the second monitor.**

Then, in chat and in this order:
1. **The study-gap list again**, if the interview is not imminent. It matters more than the sheet.
2. **The layout in one line per zone**, so the user knows where to look before the call starts rather than discovering it mid-answer.
3. **The two or three lines worth having ready** — the opener, and the sentence that maps their own experience onto this company's exact problem.

Do not paste the sheet's contents into chat. It is a visual artifact; re-reading it as prose is what made the last one feel dense.

---

## Important Rules

1. **Predict, then allocate.** Name the three likeliest deep-dive topics in writing before building, and give the top one a quarter to a third of the sheet. Even coverage is a failure mode, not neutrality.
2. **The sheet is the glance layer, not the prep.** Lead with the study-gap list. If the user needs an hour on a topic, saying so is worth more than any layout.
3. **Density caps are hard.** 4 zones, 5 cards, 6 bullets, 2 lines, 18px floor.
4. **Verify by measurement.** Slack per column in a real viewport at the real resolution, every time, before delivery.
5. **Build it when the interview is booked, not when it starts.** Ten minutes' notice means there is no time to close a knowledge gap — which is the only thing that reliably changes the outcome.
6. **Everything sayable.** Apply the say-it-aloud test to every line the user might speak.
7. **Write to `documents/interviews/`** — gitignored and personal. Never edit the template in place; copy it.
