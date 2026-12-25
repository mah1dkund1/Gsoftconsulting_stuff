# Lab 3: benchmark

The meeting notes API's own prompt, schema and model clients, run on 3 notes (`cases.json`), 5 times each.
Numbers are in [results.md](results.md).

## Findings

- **Smaller is faster:** `llama3.2:1b` answered in 1.1 s (median), `llama3.2:3b` in 3.6 s.
- **But much worse:** 1b got the number of tasks and the assignees right in 0 of 15 runs, 3b in 10 of 15.
  1b returned one task whatever the note said, including one for a chat with nothing to do.
- **3b's miss** was the same note every time: it gave Bilal the certificate task and dropped the email task.
- **Valid is not correct:** both models produced valid output 15 of 15 times, because the schema fixes the shape only.
- **Cost:** local runs are free. At Gemini's list price the same tokens would cost about $0.16 to $0.19 per 1,000 requests.

## Limits

- Gemini is not included yet: there is no API key.
- Three short notes. At temperature 0 repeats are nearly identical, so this is closer to 3 test cases than 15.
- Latency was measured on one laptop CPU (i7-1185G7, 16 GB, no dedicated graphics).

## Run it

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python run_benchmark.py      # needs Ollama with llama3.2:1b and llama3.2:3b
```

Put `GEMINI_API_KEY` in `meeting_notes_api/.env` to add Gemini.
