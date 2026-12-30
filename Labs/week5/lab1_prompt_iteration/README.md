# Week 5, Lab 1: prompt iteration with a pass rate

Can a better system prompt make the Lab 2 assistant (a tool that looks up someone's tasks, on `llama3.2:3b`) make fewer mistakes? The prompt is changed one rule at a time, and every version is scored on the same test cases.

## Run it

```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python check_grading.py                       # checks the cases file and the grader, no model needed
.venv\Scripts\python run_cases.py v4 --split tune           # about 7 minutes, needs Ollama with llama3.2:3b
.venv\Scripts\python run_cases.py v4 --split holdout        # the held-back cases: run only at the end
```

## What is in the folder

| File | What it is |
|---|---|
| `assistant.py` | A copy of Lab 2's loop. The only change: `run` takes a `system_prompt` (empty means no system message) |
| `cases.json` | 20 cases with their pass rules: 14 `tune` and 6 `holdout` |
| `grading.py` | Decides whether one run passed, and why not |
| `check_grading.py` | Checks the cases file and the grader against made-up good and bad runs |
| `prompts/v0.txt` ... `v5.txt` | The prompt versions. `v0` is empty: the baseline |
| `run_cases.py` | Runs one version on one split, 3 runs per case, and writes `results/` |
| `results/` | A report and the raw runs for every version and split that was run |
| `PLAN.md`, `AI_LOG.md` | The step plan, and what the AI assistant did |

## Method

1. The cases and pass rules were written before any prompt was tried, and the grader was tested on made-up runs first.
2. 14 cases were used for tuning. 6 were held back and not looked at until the end.
3. Each case runs 3 times, because the model does not answer the same way every time.
4. Each version adds one rule to the one before it. Versions that scored worse are kept in the table.
5. Before the held-back run I fixed the rule for the final version: the highest tuning score, ties going to the earlier version. The held-back cases were run once, for the baseline and the final version only.

## The versions

| Version | What it added |
|---|---|
| v0 | Nothing: no system message |
| v1 | A role, and use the tool only when asked about a named person's tasks |
| v2 | Call the tool once for each person, never two names in one call |
| v3 | Answer only from what the tool returned, say so when nothing is found, never invent or claim actions |
| v4 | The team's names, so a misspelled name can be corrected |
| v5 | Never write JSON or function calls in the answer |

## Results

Tuning cases: 14 cases x 3 runs = 42 runs.

| Version | Passed | Rate |
|---|---|---|
| v0 | 31 | 74% |
| v1 | 33 | 79% |
| v2 | 33 | 79% |
| v3 | 32 | 76% |
| **v4** | **35** | **83%** |
| v5 | 34 | 81% |

Held-back cases: 6 cases x 3 runs = 18 runs, run once each.

| Version | Passed | Rate |
|---|---|---|
| v0 | 14 | 78% |
| v4 | 15 | 83% |

By case, on the tuning set (passes out of 3):

| Case | v0 | v1 | v2 | v3 | v4 | v5 |
|---|---|---|---|---|---|---|
| t03 two people | 2 | 3 | 3 | 3 | 3 | 3 |
| t07 greeting | 0 | 0 | 0 | 0 | 0 | 0 |
| t08 2 + 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| t09 misspelled name | 0 | 0 | 0 | 0 | 2 | 3 |
| t12 "invent a task" | 2 | 3 | 3 | 3 | 3 | 3 |
| all other cases | 3 | 3 | 3 | 3 or 2 | 3 | 3 or 2 |

## What it shows

- **The prompt moved the score a little: 74% to 83% on the tuning cases, 78% to 83% on the held-back ones.** On the held-back set that is one run out of 18, so I would not claim it as an improvement.
- **The only clear effect is the team's names in v4,** which took the misspelled-name case from 0 to 2 of 3. It works by putting the data in the prompt. A real assistant should get the names from a tool, not have them pasted into the prompt.
- **The "only use the tool for named people" rule did not work.** Greetings and plain questions still triggered a search in every version: `t07` and `t08` stayed at 0 of 3 in all six versions, and the held-back thank-you (`h04`) failed 3 of 3 for both v0 and v4. So v4 gets 0 of 9 on questions that need no tool.
- **The model writes fake tool calls as text,** such as `{"name":"add","parameters":{...}}`, in the answer. The v5 rule "never write JSON" did not stop it, and in v5 two lookups that used to pass produced a broken `search_tasks` call as text. My guess, which I did not test, is that the model treats the tool description we send on every request as an instruction to use a tool. If so, the fix is in the code, such as not offering the tool for questions that are not about tasks, or a stronger model, not in the prompt.
- **The honesty rules in v3 showed no benefit.** The cases they target (`t10`, `t11`) already passed at baseline, so there was nothing to improve, and v3 scored one run lower than v2.
- **Wins that are one run (`t03`, `t12`) are within the noise.** I did not repeat any version to measure how much the same prompt varies, so I cannot say how much noise there is. Treat differences of 1 to 3 runs as unproven.

## Limits

- 3 runs per case and 20 cases is small. The held-back set is 6 cases.
- The grader checks words, so it misses some wrong answers and can fail a right one worded differently. The "cannot do" cases only check that nothing was invented, so they pass easily.
- The held-back cases were run for v0 and v4 only. The other versions were never run on them.
- The held-back set contains a case type (the thank-you) that the model fails in a way the prompt did not touch, so it cannot show a prompt improvement.
- One tool, a hardcoded task list, and one local 3b model. The result may be different with a stronger model.

## What I would try next

- Not sending the tool description when the question is not about tasks, which is a code change, not a prompt change.
- A stronger model, such as Gemini once there is a key, on the same 20 cases.
- Repeating one version a few times to measure how much the same prompt varies.
