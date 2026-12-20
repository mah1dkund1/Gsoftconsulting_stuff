# Lab 2: temperature

The same prompt (`prompt.txt`) and meeting note (`notes.txt`) sent 10 times each at temperature 0, 0.7 and 1.5.
Numbers are in [results.md](results.md), every reply in [outputs.json](outputs.json).

The note holds three tasks: renew the SSL certificate (nobody named, before March 3), email the client (Bilal),
and look at the slow dashboard (Ahmar, maybe).

## Findings

- **Variance rises with temperature:** 2 different replies out of 10 at 0, 8 at 0.7, 10 at 1.5.
- **Temperature 0 was not fully identical:** the first run differed from the other nine.
- **Consistent is not the same as correct:** the reply repeated 9 times at temperature 0 found only 1 of the 3 tasks.
- **Higher temperatures invented details,** such as the years 2023 and 2024 for "March 3".
- **`"null"` as text:** the model often wrote the string `"null"` where JSON `null` was asked for.
- **Invalid output happens at every temperature,** so replies have to be validated.

## Limits

- One small local model, one prompt, 10 runs per temperature.
- No JSON schema was given to the model, unlike in the API, so format errors are likely more frequent here.
- Similarity is character-based (`difflib`): it measures how alike replies look, not what they mean.

## Run it

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python run_temperature.py      # needs Ollama with llama3.2:3b, takes about 3 minutes
```
