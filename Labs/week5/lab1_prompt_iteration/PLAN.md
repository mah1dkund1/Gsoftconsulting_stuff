# Week 5, Lab 1: prompt iteration with a pass rate

## Goal

Improve the system prompt of the Lab 2 assistant on purpose, and prove each change with a pass rate: change the prompt, run a fixed set of cases, record how many pass. A change only counts if the number improves.

Rules for this lab:
- The code stays fixed. Only the system prompt changes, so a change in the pass rate can be credited to the prompt.
- Cases and what counts as a pass are written down before any prompt is tried.
- Each case runs 3 times, because the model is not deterministic.
- Local `llama3.2:3b` through Ollama, plain `httpx`. The lab is independent: the loop is a copy of Lab 2's.
- One small step at a time. Explain before the code, walk through it after.

## Steps

- [x] **1. Setup and the copied assistant.** Own folder, venv and requirements. `assistant.py` is Lab 2's loop with one change: `run` takes a `system_prompt` (empty means no system message) and prints its trace only when asked.
  - Sees: the same behaviour as Lab 2, and a system message changing the model's answer.
  - Concept: the system message is the standing instruction, and the thing this lab varies.
- [x] **2. The test set.** Cases with checks, written before any prompt change. Starts from the 12 questions in Lab 2's `break_it.py`, with a pass rule for each.
  - Sees: a list of cases and what passing means.
  - Concept: decide what "right" means before measuring.
- [ ] **3. Baseline (v0).** No system prompt. Measure the pass rate, 3 runs per case. This is the number to beat.
  - Sees: the starting pass rate.
  - Concept: a baseline.
- [ ] **4. Prompts as versioned files.** `prompts/v1.txt`, `v2.txt` and so on, and a runner that takes a version and reports its pass rate.
  - Sees: one command per version.
  - Concept: prompts are files with a history, not strings in code.
- [ ] **5. Iterate.** One change per version, re-run, record in a table: version, what changed, pass rate. Versions that hurt stay in the table.
  - Sees: which changes help and which do not.
  - Concept: change one thing at a time.
- [ ] **6. Write-up.** What helped, what did not, and a check on cases that were not used while tuning, so the final score is not flattering.
  - Sees: a README with the table and an honest conclusion.
  - Concept: tuning on the cases you grade on overstates the result.

## After the build

- [ ] README with how to run it and the results table.
- [ ] AI-assistance note (`AI_LOG.md`).
- [ ] Quiz, one question at a time.

## What this lab leaves out

No change to the loop or the tool, no second tool, no database, no LangChain. Those belong to the other Week 5 labs and the real project.

## Risks

- Three runs per case is a small sample, and a difference of one pass is within the noise.
- A prompt tuned on the same cases it is graded on will look better than it is. Step 6 holds some cases back.
