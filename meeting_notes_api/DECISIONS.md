# Decision log

| # | Decision | Why | Cost of it |
|---|---|---|---|
| 1 | New project instead of extending the Week 3 API | Chosen over the roadmap's suggestion, to start clean | Auth is not reused |
| 2 | Gemini Flash-Lite as main model, Ollama as second | Free; Gemini publishes paid prices; the local model needs no key | Free-tier content may be used by Google; the local model is slower and weaker |
| 3 | Plain `httpx` instead of provider SDKs | Both providers are one POST; errors and retries stay visible; easy to fake | Request formats are maintained by hand |
| 4 | One small `LLMClient` interface | Swap providers by configuration; needed for the model benchmark | Provider-specific features do not show through it |
| 5 | No repositories layer yet | There is no database, so it would hold nothing | Add it when something has to be stored |
| 6 | Schema sent to the provider and checked again with Pydantic | Provider-side JSON modes reduce bad output but do not guarantee it | The check is done twice |
| 7 | Every field required, extra fields rejected | A missing `due` must not silently become null | A few more retries |
| 8 | Two separate retry budgets | A busy server and a bad answer are different problems | Worst case is 9 calls for one request |
| 9 | Timeouts are retried | Often temporary | A request can take three timeouts before failing |
| 10 | Truncated output is retried with double the token limit | The same limit would cut it off again | A truncated call is paid for and thrown away |
| 11 | Waits over 20 s are not attempted | A daily quota will not reset during a request | The client has to retry later |
| 12 | `due` is kept in the notes' own words | Turning "Friday" into a date needs the meeting date | Callers cannot sort by date |
| 13 | Temperature 0 and minimal thinking | Extraction should be repeatable and cheap | Temperature 0 does not guarantee identical output |
| 14 | A small React page, served by the API | For demos; one address, no CORS. Extra to the brief, which asked for no front end | A second toolchain (Node) |
