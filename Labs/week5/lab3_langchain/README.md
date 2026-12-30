# Week 5, Lab 3: the same flow in LangChain

The Lab 2 assistant (one `search_tasks` tool, `llama3.2:3b` through Ollama) rebuilt with LangChain, and compared with the loop written by hand on code size, control and debuggability.

LangChain 1.7.1 and `langchain-ollama` 1.2.0, with `create_agent` for the loop. The library changes quickly, so another version may differ.

## Run it

```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python agent.py "What tasks do Sara and Bilal have?"   # needs Ollama with llama3.2:3b
.venv\Scripts\python check_errors.py        # forces each error path with a scripted fake model, no Ollama needed
.venv\Scripts\python count_lines.py         # the code-size numbers below
.venv\Scripts\python run_cases.py           # Lab 1's 14 tuning cases, 3 runs each, about 7 minutes
.venv\Scripts\python check_result_format.py # a small extra check, see "Behaviour"
```

## What is in the folder

| File | What it is |
|---|---|
| `agent.py` | The LangChain version: the tool, its arguments check, and `create_agent` with two pieces of middleware |
| `check_errors.py` | What LangChain does when the model's tool call goes wrong, using a scripted fake model |
| `count_lines.py` | Counts the lines of code in `agent.py` and Lab 2's `tool_loop.py` |
| `run_cases.py` | Runs Lab 1's cases and grader on the LangChain agent. Lab 1's files are read from `../lab1_prompt_iteration` so both versions are scored the same way |
| `check_result_format.py` | An exploratory check of one possible cause of a score difference |
| `results/` | The report and raw runs from `run_cases.py` |

## Code size

| | Hand-written (Lab 2) | LangChain (Lab 3) |
|---|---|---|
| Lines of code | 91 | 63 |
| Installed packages | 12 | 42 |
| Size of `site-packages` | 28 MB | 65 MB |

Lines are counted without blanks, comments and docstrings, and both files do the same job: the tool, the arguments check, the model call, the loop, error handling and the trace.

LangChain saves about 30 lines because it supplies the loop, the tool dispatch, the message bookkeeping, and the handling of unknown tools and invalid arguments. It also builds the tool description for the model from the Pydantic model, so there is one definition. Lab 2 has a hand-written schema and a Pydantic model that must be kept in step. The price is 30 more packages, and code you did not write between your function and the model.

## Control

I forced each error path with a scripted fake model (`check_errors.py`).

| Situation | Hand-written | LangChain |
|---|---|---|
| The model asks for a tool that does not exist | I wrote the check, and the message the model sees | Handled by default: `Error: delete_tasks is not a valid tool, try one of [search_tasks].` |
| Invalid arguments | I wrote the check and the message | Handled by default, with a message naming the fields, and the model's corrected retry then worked |
| One good and one bad call in the same reply | Both get a result, in order | Same |
| **The tool itself raises** | I catch it and send the error to the model | **The whole run crashes** (`RuntimeError: database is down`). `ToolErrorMiddleware` is needed, and it is opt-in |
| Endless bad calls | Stops at `MAX_STEPS` with my own error | `ModelCallLimitMiddleware` stops it with `ModelCallLimitExceededError` |
| The exact text the model sees | Mine | LangChain's defaults, changed through middleware |
| The shape of a tool result | `{"result": ...}`, my choice | The bare return value, unless the tool wraps it |
| The system prompt | A parameter | A parameter (`system_prompt=`) |
| The trace | Printed live inside the loop, with time per call | Built afterwards from the returned messages. Live streaming exists, and I did not use it |

The one that matters is the tool that raises. If I had not tested it, the LangChain agent would have crashed in production on the first tool failure. The LangChain documentation describes this as deliberate, so internal errors are not shown to the model or the user by default. That is a fair point, and it applies to my own versions too: Lab 2 and `agent.py` both send the raw exception text to the model, which can leak internals.

## Debuggability

The same failure in both: Ollama unreachable.

| | Hand-written | LangChain |
|---|---|---|
| Traceback | 23 frames, 70 lines | 39 frames, 114 lines |
| Last line | `httpx.ConnectError: ... actively refused it` | The same line |
| Where it passes through | `httpx` | `langgraph`, `langchain_core`, `langchain_ollama`, `ollama`, then `httpx` |

Both end on the real cause, and the LangChain path to it is 16 frames longer. I did not test LangChain's debug and tracing options, so I cannot compare how easy it is to see exactly what was sent to the model. In the hand-written loop that is one `print(messages)`.

## Behaviour

Lab 1's 14 tuning cases, no system prompt, 3 runs each, the same grader:

| | Passed |
|---|---|
| Hand-written loop (Lab 1, v0) | 31 of 42 (74%) |
| LangChain agent | 28 of 42 (67%) |

The cases that differed were `t03` (two people: 2 of 3 vs 0 of 3), `t11` (3 vs 1) and `t12` (2 vs 3). In the LangChain `t03` and `t09` failures the model invented tasks after an empty search result.

I suspected the tool-result shape, because LangChain passes a bare `[]` and Lab 2 passes `{"result": []}`, and tested it (`check_result_format.py`). It does not explain the gap:

| Setup | t03 | t09 | t11 |
|---|---|---|---|
| Bare list, main run | 0 of 3 | 0 of 3 | 1 of 3 |
| Bare list, the check (the same setup again) | 2 of 3 | 0 of 3 | 2 of 3 |
| Wrapped as `{"result": ...}` | 0 of 3 | 0 of 3 | 3 of 3 |

The same setup scored 0 then 2 of 3 on `t03`. **The difference between the two versions is within the run-to-run noise, so I cannot say LangChain gives better or worse answers.** This is also the first measure of how much one setup varies with 3 runs: up to 2 of 3 on one case.

## What I would say

- For this one-tool assistant, LangChain is about a third less code and handles unknown tools and invalid arguments without any code from me. It costs 30 more packages and deeper tracebacks, and it has defaults I only found by testing, such as a crash on a failing tool.
- The hand-written loop is longer, but every decision is visible, and it is the one I can explain without notes. That is a reason to learn it first, not a reason to prefer it forever.
- I only built one tool. The saving may grow with several tools and with middleware such as retries or human approval, which I did not try.

## Limits

- One tool, one model, one version of LangChain.
- 3 runs per case. The behaviour result is inside the noise.
- The two versions differ in more than the loop: the tool-result shape, how messages are encoded for Ollama, and the default error texts. A difference could come from any of them.
- I did not test LangChain's debug flags, tracing, streaming, or `exit_behavior="end"`.
