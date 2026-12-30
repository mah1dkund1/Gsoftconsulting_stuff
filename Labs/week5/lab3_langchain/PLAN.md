# Week 5, Lab 3: the same flow in LangChain

## Goal

Rebuild the Lab 2 flow with LangChain and compare it with the hand-written loop on code size, control and debuggability.

## Steps

- [x] **1. Setup.** Own folder and venv, LangChain 1.7.1, `langchain-ollama` 1.2.0.
- [x] **2. The same flow in LangChain.** `agent.py`: the same tool and arguments check, the same model, a step limit, a trace.
- [x] **3. Control.** Force each error path and note what LangChain does by default (`check_errors.py`).
- [x] **4. Code size.** Count the lines and packages of both (`count_lines.py`).
- [x] **5. Debuggability.** Cause the same failure in both and compare what you see.
- [x] **6. Behaviour.** Run Lab 1's tuning cases through the LangChain agent with Lab 1's grader (`run_cases.py`), and check one possible cause of a difference (`check_result_format.py`).
- [x] **7. Write-up.** README with the comparison, and `AI_LOG.md`.

## After the build

- [ ] Quiz, one question at a time.

## What this lab leaves out

No second tool, no database, no changes to Labs 1 and 2. LangChain's tracing, streaming and debug options were not tried.
