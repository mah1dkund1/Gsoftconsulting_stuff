# Week 4 experiment report: tokens, temperature and model choice

All experiments ran on a laptop (i7-1185G7, 16 GB, no dedicated graphics) with free, local tools.

## 1. Tokenization: English, Urdu, code

Total tokens for 3 short samples of each:

| Tokenizer | English | Urdu | Python code |
|---|---|---|---|
| `cl100k_base` (OpenAI, older) | 118 | 455 | 141 |
| `o200k_base` (OpenAI, newer) | 117 | 168 | 142 |
| `llama3.2:3b` | 121 | 315 | 144 |

The same message costs **1.4 to 3.9 times more tokens in Urdu** than in English, depending on the tokenizer. Code costs about 1.2 times.

## 2. Temperature: one prompt, 10 runs each (`llama3.2:3b`)

| | 0 | 0.7 | 1.5 |
|---|---|---|---|
| Different replies | 2 | 8 | 10 |
| Similarity between replies | 91% | 68% | 60% |
| Valid JSON in the asked shape | 9 | 7 | 8 |

Higher temperature gave more variation, and some replies added a year the notes never mentioned. Temperature 0 was not fully
identical, and its usual answer (9 of 10) found only 1 of 3 tasks: **consistent is not the same as correct.**

## 3. Benchmark: task extraction, 3 notes x 5 runs, temperature 0

| | `llama3.2:1b` | `llama3.2:3b` |
|---|---|---|
| Median latency | 1.1 s | 3.6 s |
| Valid output | 15/15 | 15/15 |
| Right tasks and assignees | 0/15 | 10/15 |
| Cost per 1,000 requests, local | $0 | $0 |
| Same tokens at a hosted list price* | $0.16 | $0.19 |

The 1B model was over three times faster but returned one task whatever the note said. **Valid output says nothing about accuracy.**

## What this means for the API

- Use temperature 0, and keep validating every reply.
- Use the 3B model rather than the 1B. It still misses tasks, so it is not yet reliable enough on its own.
- Measure accuracy separately with notes whose correct answer is known.
- Expect Urdu input to cost noticeably more.

## Limits

Small samples (3 notes or texts, 10 or 5 runs) and only local models were run, so read these as indications. Temperature was tested
without a JSON schema; the API and the benchmark use one.

\*Gemini 3.5 Flash-Lite, $0.30 input and $2.50 output per million tokens, as read on 19 December 2026. No paid model was called.
