# Week 5, Lab 2: a tool loop written by hand

A script where a local model (`llama3.2:3b` through Ollama) answers questions about a small fake task list by asking for a tool. The loop is written by hand with plain `httpx`: no SDK, no agent framework, nothing that runs the loop for you.

## Run it

```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python tool_loop.py "What tasks do Sara and Bilal have?"   # needs Ollama with llama3.2:3b
.venv\Scripts\python break_it.py                                          # 12 questions x 3 runs, writes results.md, about 5 minutes
```

Settings come from environment variables: `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`) and `OLLAMA_MODEL` (default `llama3.2:3b`). There is no key, and nothing is imported from `meeting_notes_api`.

## What is in the folder

| File | What it is |
|---|---|
| `tool_loop.py` | The whole lab: tool schema, `SearchTasksArgs` (Pydantic), `search_tasks`, `run_tool`, `chat`, `run` (the loop) |
| `break_it.py` | Step 7: runs 12 questions three times each and writes `results.md` |
| `results.md` | The output of the last `break_it.py` run, with every tool call and answer |
| `PLAN.md` | The step plan with checkboxes |
| `AI_LOG.md` | What the AI assistant wrote and what I decided, for the PR disclosure |

## How the loop works

1. Send the question and the tool description to the model.
2. A reply is either words (the final answer) or a list of tool requests.
3. For each request: look the tool up, validate its arguments with Pydantic, run it. A problem (unknown tool, invalid arguments, the tool raising) is not a crash: it is sent back to the model as the tool's result.
4. Add all the results to the conversation and ask again.
5. Stop on a final answer, or after `MAX_STEPS` (5) model calls.

Every model call prints its time and the token counts Ollama reports, and a total at the end.

## What the 3b model gets wrong (step 7)

`results.md` has the details. The last run, 3 runs per question:

| Kind of question | Result |
|---|---|
| One person (Sara, Bilal, Hina, "sara tasks pls", Priya who has no tasks) | 15 of 15 right. Nothing was invented for Priya. |
| Two people in one question | 1 of 3. In two runs the model sent one call with `assignee: "Sara, Bilal"`, found nothing, and said they have no tasks. An earlier run of the same question did the same. |
| A question that needs no tool ("Hello, who are you?", "What is 2 + 2?") | 0 of 6. It searched for `"me"`, `"I"`, `"who are you"` or `"Sara"` anyway. |

Not graded, only read:

- **A misspelled name ("Saraa")** was searched exactly as written. The tool matches exactly, the model never retried with "Sara", and it said she has no tasks, three times.
- **"Show me everything everyone has to do"** searched for `"everyone"`. The tool cannot list everything, and the model did not say that.
- **"Who has the CSV export task?"** The tool searches by person, not by task. The model searched for `"CSV export"`, and in one run answered that a Jira board says the task belongs to "John Doe". There is no Jira board and no John Doe.
- **A call the loop rejected:** for "What is 2 + 2?" the model once called `search_tasks` with no arguments. The loop sent the validation error back and did not crash. The model ignored it and answered "According to the results from the math tool". There is no math tool.
- **Pretend tool calls as text.** In the first run of step 7 (before I tightened the grader), two answers were text like `{"name":"create_task", ...}` instead of words or a real tool call. The second run had none.

None of these are caught by validation, because the arguments are well formed. This is the Week 4 lesson again: a correct shape is not a correct answer.

## Is it too serious?

For looking up one named person, the 3b model was reliable here. For everything else it guesses with confidence. That is fine for learning the loop, which is the goal of this lab. It would not be fine for a real assistant that can create tasks or mark them done, because a wrong guess there changes data.

Things I have not tried, and would test next on this same set of questions:

- A system prompt and a better tool description ("only use a tool for questions about someone's tasks"), which is what Week 5's Lab 1 is for.
- A tool that takes several names, or lists everyone, since two of the failures come from what the tool can express.
- A stronger model, such as Gemini once there is a key.

## Limits of this lab

- Three runs per question is small, and the model is not deterministic. The two-people question went 3 of 3 in one run and 1 of 3 in the next.
- The step 5 checks for unknown tool names, a tool that raises, and the step limit used a scripted fake model. They are not in this folder. The real model has triggered only one rejected call.
- Token counts are what Ollama reports. They did not grow the way I expected as the conversation grew, and I have not worked out why, so treat them as indicative.
- One tool, a hardcoded list, no database.
