# Week 5 project: a task assistant with tools

An assistant that answers in plain language and acts on a small task database through three tools: search tasks, create a task, mark a task done. Built on the hand-written loop from Lab 2, with raw `httpx` against a local Ollama model (`llama3.2:3b`).

## Requirements from the brief

- 3 or more tools, built with the raw approach first.
- Prompts stored as versioned files.
- A 20-case test set with a measured pass rate, before and after prompt changes.
- Tool inputs validated, invalid calls rejected, tool failures handled.
- A one-page decision memo.
- A small database. **Still to confirm with the supervisor:** a database here, instead of a tool that queries the Week 3 API.

## Steps

- [x] **1. Database.** SQLite, one table, parameterised SQL only, with tests.
- [x] **2. Tools.** Search, create and mark done, each with a validated arguments model, errors the model can read, and tests. No model needed.
- [x] **3. The loop.** The Lab 2 loop on the three tools, a command-line entry point, and tests with a fake model.
- [ ] **4. Prompts as versioned files.** `prompts/v0.txt` and so on, and a loader.
- [x] **5. The 20 cases.** 14 for tuning and 6 held back, graded by what happened in the database, with a tested grader.
- [ ] **6. Measure and iterate.** Baseline, prompt changes one at a time, then the held-back cases once. A before-and-after table.
- [ ] **7. Write-up.** `MEMO.md` (one page), `README.md`, `AI_LOG.md`.

## After the build

- [ ] Quiz, one question at a time.
- [ ] Pull request.
- [ ] Supervisor confirmation of the database.

## Decisions made up front

- SQLite from the standard library: one file, no server.
- The search tool has optional filters (person, status, words in the title), so "list everything" and "who has the CSV task?" can work. The Lab 2 tool could not do either.
- Temperature 0, because an assistant that changes data should not be random. This differs from Labs 1 and 2, which used the default.
- Cases are graded by the final state of the database and the tools called, not only by words in the answer. A rejected call is counted, but a case is judged by its outcome.
- When a tool fails unexpectedly the model is told only that it failed. The details go to the log, because raw exception text can leak internals (a point from Lab 3).
- The final prompt version is chosen by a rule fixed before the versions were run: fewest wrong writes, then the highest pass rate on the tuning cases, then the earlier version. The held-back cases are run once, for the baseline and the final version only.
- No guard against writes yet (such as asking for confirmation). The baseline will show whether one is needed.

## What this leaves out

No web server, no login, no second model provider, no LangChain. One user, one process.
