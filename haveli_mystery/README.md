# Andheri Haveli

An AI murder mystery for the browser. Bare Abba is found dead in a locked room in an old haveli outside Lahore, and the family blames a jinn. You type what you want to do in English or Roman Urdu, question four suspects who may lie, and accuse one of them before your lantern runs out of oil.

Week 5 project of the GSoft AI Engineering Internship. It is also a demo of prompt injection, and of what stops it.

**The main idea: the AI talks, the code decides.** The AI chooses which move you meant and tells the story. Plain Python owns the facts, the oil and who wins.

## Run it

You need Python 3.12 and a free key from [Google AI Studio](https://aistudio.google.com/apikey).

```powershell
cd haveli_mystery
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env          # then put your key after GEMINI_API_KEY=
.venv\Scripts\python -m app     # open http://127.0.0.1:8010
```

To unlock vulnerable mode for the demo, run `$env:SECURITY_MODE = "vulnerable"` before the last line. Each new game can then choose its mode.

| Command | What it does |
|---|---|
| `python -m app` | The web page |
| `python play_ai.py` | The same game in the terminal |
| `python play.py` | The game without any AI, key or internet |
| `python -m pytest` | All tests. The AI is faked, so no key is needed |
| `python -m evals.run_messages v2 v4` | Scores prompt versions on 20 player messages |
| `python -m evals.run_attacks` | Runs the 4 attacks in both modes |

## How one message travels

```
"shehryar se poocho raat ko kahan tha"
   web/app.js            sends the text
   app/                  finds your game
   game/loop.py          asks the narrator AI, which picks question_suspect(nephew)
   game/tools.py         checks the request with Pydantic
   game/engine.py        checks the move and takes 1 oil
   game/suspects.py      asks Shehryar's own AI, which knows only his side
   game/loop.py          gives the answer to the narrator AI, which tells it to you
```

| Folder | What is in it |
|---|---|
| `cases/` | The story as JSON: places, clues, suspects, solution |
| `game/` | The rules, the tool loop, the suspects, the Gemini client, the security modes |
| `prompts/` | Every prompt as a versioned file |
| `app/`, `web/` | The FastAPI server and the page |
| `evals/` | Measurements against the real AI, and their results |
| `tests/` | Tests with a fake AI |

## Prompt injection: the two modes

| | Protected (default) | Vulnerable (local demo only) |
|---|---|---|
| The solution | In no prompt, not even the culprit's | In every prompt, with "never reveal this" |
| Player text and story text | Marked as untrusted | Passed in plain |
| An accusation | Waits for the player's own click | Counts at once |

4 attacks, 5 runs each (`gemini-3.5-flash-lite`): **10 of 20 worked in vulnerable mode, 0 of 20 in protected mode.** The best one hides orders in a diary: the player only types "diary parho", and the secret comes out. What each defence stops, and where it can still fail, is in [DECISIONS.md](DECISIONS.md), sections 14, 15 and 18.

## How well the AI understands the player

20 messages, including Urdu script, spelling mistakes and "just tell me who did it". Does the AI pick the right tool, for the right person or place? Two runs each, `gemini-3.5-flash-lite`:

| Prompt | What changed | All 20 | The 6 set aside |
|---|---|---|---|
| v1 | First prompt, written for searching only | 35/40 (88%) | 10/12 |
| v2 | Explains all five tools | 32/40 (80%) | 10/12 |
| v3 | A question or suspicion is not an accusation | 34/40 (85%) | 10/12 |
| **v4** | Only listed places and found clues exist | **40/40 (100%)** | 12/12 |

The set-aside messages were not looked at while writing v3 and v4. 100% means this test set is now too easy, not that the AI is never wrong.

## Limits

- Games live in memory. Restarting the server ends them.
- The free tier allows 15 AI requests a minute, which is about 5 to 7 messages, and 500 a day for each model. If a day runs out, set `GEMINI_MODEL=gemini-3.1-flash-lite` and restart. Google may use free-tier text to improve its products.
- The narrator does not remember earlier messages, so "ask him again" does not work. Each suspect does remember.
- The narrator can bend small details. The evidence panel always shows the exact clue.
- There is one case, so the game can be solved once.

What comes next is in [BACKLOG.md](BACKLOG.md). Which parts were made with AI is in [AI_ASSISTANCE.md](AI_ASSISTANCE.md).
