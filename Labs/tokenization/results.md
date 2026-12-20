# Lab 1: tokenization

Totals over 3 samples per language.

## Tokens

| Tokenizer | English | Urdu | Code (Python) |
|---|---|---|---|
| characters (for reference) | 523 | 488 | 538 |
| cl100k_base | 118 | 455 | 141 |
| o200k_base | 117 | 168 | 142 |
| llama3.2:3b | 121 | 315 | 144 |

## Tokens compared with English

| Tokenizer | English | Urdu | Code (Python) |
|---|---|---|---|
| cl100k_base | 1.00x | 3.86x | 1.19x |
| o200k_base | 1.00x | 1.44x | 1.21x |
| llama3.2:3b | 1.00x | 2.60x | 1.19x |

## Characters per token

| Tokenizer | English | Urdu | Code (Python) |
|---|---|---|---|
| cl100k_base | 4.4 | 1.1 | 3.8 |
| o200k_base | 4.5 | 2.9 | 3.8 |
| llama3.2:3b | 4.3 | 1.5 | 3.7 |

## Input cost of 1 million such requests at $0.30 per million tokens

One request = one average sample. Unless the row is Gemini's own, this is an estimate: another model's token counts at Gemini's price.

| Tokenizer | English | Urdu | Code (Python) |
|---|---|---|---|
| cl100k_base | $11.80 | $45.50 | $14.10 |
| o200k_base | $11.70 | $16.80 | $14.20 |
| llama3.2:3b | $12.10 | $31.50 | $14.40 |
