# Week 19 notes: finishing a project

**What was done:** the whole project was run from a fresh copy, following only the README. Then the README was rewritten, the architecture drawn and a script for the demo video written.
**Files:** `README.md`, `docs/running.md`, `docs/architecture.svg`, `docs/demo-script.md`

## The ideas
- **Reproducible.** Somebody else gets the same result with the same steps. "It works on my computer" is not enough.
- **Fresh clone.** A new copy in an empty folder with an empty database. It is the only honest test of a README.
- **README.** The front door. Most people stay for 30 seconds: answer first, then a picture, then how to try it.
- **Architecture diagram.** One picture, few boxes, arrows in the direction in which the data flows.
- **Decision.** Not only what was chosen, but why, and what it costs.
- **Limits.** Saying what a project cannot do makes the rest believable.

## What the fresh clone showed
- From an empty folder to the star schema with 3,558,079 rides: 2 minutes 20 seconds, without an error.
- Without a Databricks account the cloud steps are skipped and the rest runs.
- **One trap:** on Linux, Airflow was not allowed to write to `data/`. The author never noticed, because the setting was hidden in a comment. It is now a line in the instructions.

## Before and after
The old README had grown by one paragraph every week. It was complete, and it was a list of commands. The new one starts with the answer. The commands moved to `docs/running.md`, the weeks to `docs/notes/README.md`.

## Three things to look at
1. The first screen of the README: can you say in one sentence what the project does?
2. "What I would point at in an interview": five findings, each in one line with a link.
3. `docs/demo-script.md`: what to show and say in three minutes.

The 10 questions are in the PDF: [`pdf/week-19.pdf`](pdf/week-19.pdf).
