# Lab 1: tokenization

The same content in English, Urdu and code (`samples/`, 3 of each), counted with three tokenizers.
Numbers are in [results.md](results.md).

## Findings

- **Urdu costs more for the same message:** 1.4x the English tokens with `o200k_base`, 2.6x with Llama 3.2, 3.9x with `cl100k_base`.
  It has slightly fewer characters than English, so the difference comes from the tokenizer, not the length of the text.
- **The tokenizer matters:** the newer `o200k_base` needs about a third of the tokens `cl100k_base` needs for Urdu,
  while the two are almost identical on English and code.
- **Code costs about 1.2x English** with all three.

## Limits

- Three short samples per language, so treat the ratios as indications.
- The code samples express the same ideas as code; they are not a word-for-word translation.
- Llama counts include one start-of-text token per sample.
- Only input tokens are compared. The costs apply Gemini's price to other models' counts, so they are estimates.

## Run it

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python count_tokens.py      # needs Ollama with llama3.2:3b
```

Set `$env:GEMINI_API_KEY` first to add Gemini's own counts.
