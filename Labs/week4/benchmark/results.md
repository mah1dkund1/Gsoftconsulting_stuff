# Lab 3: benchmark

3 meeting notes, 5 runs each, temperature 0.

| Measure | llama3.2:1b | llama3.2:3b |
|---|---|---|
| First call (includes loading) | 7.9 s | 16.6 s |
| Median latency | 1.1 s | 3.6 s |
| Slowest | 1.4 s | 4.9 s |
| Average input / output tokens | 319 / 26 | 319 / 36 |
| Failed calls | 0 of 15 | 0 of 15 |
| Valid output | 15 of 15 | 15 of 15 |
| Right number of tasks | 0 of 15 | 10 of 15 |
| Right assignees | 0 of 15 | 10 of 15 |
| Cost per 1,000 requests | $0.000 | $0.000 |
| Same tokens at Gemini list price | $0.161 | $0.185 |
