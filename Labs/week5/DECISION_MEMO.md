# Decision memo: how much AI does each job need?

**Recommendation:** use one AI call for meeting notes, a hand-written tool loop for order questions, and plain code with AI only as the reader for invoices. Start with the simplest approach that works, and keep every decision about money or access in code.

The three scenarios are my own examples. "Measured" means from my own labs, which used small samples.

## The three choices

| | Meeting notes to tasks | Order status chat | Invoice approval |
|---|---|---|---|
| **Choice** | One AI call, checked JSON | Tool loop by hand | Code decides, AI only reads |
| **Rejected** | Tool loop: nothing to choose between | LangChain: little to save with 3 or 4 tools | AI agent that approves: cannot be audited |
| **Accuracy** | The weak point. Measured: 10 of 15 right with a small local model, although 15 of 15 were valid JSON | Depends on picking the right tool, so it needs a fixed test set | Rules are exact. Only the reading can be wrong, so totals are checked again in code |
| **Cost** | Lowest: about $0.19 per 1,000 requests at a hosted price, calculated from measured tokens | About 2 to 3 calls per message. In the haveli game a call averaged $0.0003 | One call per invoice |
| **Latency** | One call. Measured: 3.6 s on a laptop | Calls add up. Measured: 0.8 s each (median), so about 2 s per message | Not important: nobody is waiting |
| **Maintainability** | One prompt, one schema | About 90 lines I can explain, and a 23-frame traceback. LangChain: 63 lines, 39 frames, 42 packages against 12 | Rules are ordinary code with ordinary tests |

## What my tests changed

- **Valid is not correct.** Checking the shape of an answer does not check its content. Accuracy needs its own test set.
- **The model matters more than the prompt.** With the same prompt, a local 3B model chose correctly in 1 of 6 messages and Gemini in 6 of 6.
- **A prompt is not a lock.** With the secret in the prompt, my attacks got it out in 10 of 20 runs. With the secret left out, 0 of 20. So the order chat checks ownership in code, and the invoice reader cannot approve anything.

## When I would change my mind

- **Notes:** if tasks must be matched against an existing list, add a search tool and move to a loop.
- **Orders:** if it grows to many tools, or chats must pause and resume over days, a framework starts to pay for itself.
- **Invoices:** I would not move approval to AI. I would only raise the limit under which no person is needed.

## Limits

The hosted free tier allows 15 requests a minute and may use our text to improve the provider's products. Real customer or invoice data needs a paid plan or a local model.
