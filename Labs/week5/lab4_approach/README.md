# Week 5, Lab 4: choosing an approach for six business scenarios

The brief asks for six scenarios but does not name them, so **these six are my own choice**. Numbers marked "measured" come from my own labs; everything else is judgement.

## The approaches, from simplest to most complex

| Approach | What it is | Use it when |
|---|---|---|
| Plain code | No AI | The rules can be written down |
| One AI call | One prompt, one checked JSON answer | The input is free text and the output has a fixed shape |
| Search, then answer (RAG) | Find the right documents, then answer from them | The answer is in documents the model has not seen |
| Tool loop by hand | The AI picks a tool, our code runs it, repeat | The AI must choose between actions, and control matters |
| Framework agent (such as LangChain) | The same loop, supplied by a library | Many steps, integrations or saved progress that we would otherwise build |

**My rule: take the first one in the list that does the job.** Each step down adds cost, waiting time and ways to fail.

## The six scenarios

### 1. Turn meeting notes into tasks: one AI call
The text is free, but the output is always a list of tasks. There is nothing to choose between, so a tool loop would add calls and no value. Checking the JSON and asking again when it is wrong is needed, as in Week 4. **Risk:** valid JSON can still be wrong. Measured in Week 4: 15 of 15 answers were valid, and only 10 of 15 had the right tasks (`llama3.2:3b`).

### 2. Answer staff questions about HR policy: search, then answer
The answers are in the company's own documents, which change. Searching first keeps answers current and lets each one show its source. Putting every policy in the prompt costs more on every question, and fine-tuning would need repeating after each change. **Risk:** if the search finds the wrong page, the answer is confidently wrong, so it must be able to say "not found".

### 3. "Where is my order?" customer chat: tool loop by hand
The AI must choose between a few actions: find an order, check delivery, pass to a person. Three or four tools are little code, and we control exactly what the model sees and may do. Measured in the haveli game: about 2 AI calls for a simple action. **Risk:** customer text is untrusted. The code, not the prompt, must check that the order belongs to this customer.

### 4. Approve supplier invoices: plain code, with one AI call to read the document
Reading a messy PDF suits AI. Approving money does not: matching the order, the limits and duplicates are rules, and they must give the same answer every time and be auditable. **Risk:** an invoice can contain hidden instructions, like the diary in the haveli game, so the AI gets no power to approve, and a person confirms large amounts.

### 5. Weekly sales report: plain code
The numbers come from a database with fixed queries. AI adds cost and the chance of a wrong number. At most, one AI call could write a short summary of totals that the code has already calculated. **Risk:** very low without AI.

### 6. Research competitors and write a brief: framework agent
Many steps that cannot be listed in advance, several outside services, and runs long enough that progress should be saved and resumed. Building all that by hand is the work a framework saves. **Risk:** harder to debug and more to install. Measured in Lab 3: 42 packages against 12, and a 39-frame traceback against 23. Web pages are untrusted too, so the agent gets read-only tools.

## Summary

| Scenario | Approach | Main reason |
|---|---|---|
| Meeting notes to tasks | One AI call | Fixed output, nothing to choose |
| HR policy questions | Search, then answer | The facts are in documents that change |
| Order status chat | Tool loop by hand | Few tools, and control matters |
| Invoice approval | Plain code + one AI call | Money needs fixed rules |
| Weekly sales report | Plain code | No free text to understand |
| Competitor research | Framework agent | Many unknown steps and saved progress |
