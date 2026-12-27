# Week 5, Lab 2: tool loop by hand

## Goal

A script you run in the terminal. You ask "What tasks does Sara have?", and it works out the answer by calling a tool, printing every step. By the end you can rewrite the loop yourself.

Rules for this lab:
- Raw `httpx` against Ollama (`/api/chat`), no SDK, no LangChain, no agent framework, nothing that runs the loop for you.
- The lab is independent of `meeting_notes_api`. Settings come from environment variables with defaults.
- One small step at a time. Explain before the code, walk through it line by line after.
- The `/extract` service is not touched.

## Steps

- [x] **0. Setup.** Venv, `requirements.txt` (httpx, pydantic). Read the Ollama URL and model from environment variables with defaults.
  - Sees: nothing runs yet.
  - Concept: an independent lab, no imports from Week 4.
- [x] **1. One raw call.** Send the question plus the `search_tasks` schema to Ollama's `/api/chat` and print the raw reply.
  - Sees: the model replies with a tool request, not an answer.
  - Concept: what a tool schema and a `tool_calls` reply look like.
- [x] **2. Run the tool once.** Add the hardcoded task list and `search_tasks`. Read the request, run it, send the result back, print the final answer.
  - Sees: the first complete trip from question to answer.
  - Concept: the `tool` message role, and why the whole conversation is sent again.
- [x] **3. Validate arguments.** A Pydantic model for the tool's input, checked before the function runs.
  - Sees: a bad call is rejected with a readable error.
  - Concept: the model's output is untrusted input.
- [x] **4. The loop.** Wrap steps 1 to 3 in a `while` with a maximum step count. Handle several tool calls in one reply.
  - Sees: the same behaviour, now able to chain calls.
  - Concept: the stop conditions are a final answer or the step limit.
- [x] **5. Errors go back to the model.** Unknown tool, invalid arguments and a tool that raises are each returned as a tool result so the model can recover.
  - Sees: failures that do not crash the script.
  - Concept: returning errors as data.
- [x] **6. Step trace.** For every step print what the model asked for, what the tool returned and the tokens used.
  - Sees: a readable end-to-end trace.
  - Concept: reading a request's whole life.
- [ ] **7. Try to break it.** Run a set of prompts against `llama3.2:3b`: a missing assignee, a misspelled name, a question that needs no tool.
  - Sees: a short list of what the 3b model gets wrong.
  - Concept: deciding whether the errors are too serious. If they are, move on to something better.

## After the build

- [ ] Quiz, one question at a time, on the loop. On Friday you explain it without notes and modify it without AI.
- [ ] Short README with how to run the script, once the code settles.
- [ ] AI-assistance note kept up to date for the PR disclosure (where it lives is still to be decided).

## What this lab leaves out

No database, no second or third tool, no prompt versioning, no 20-case test set and no LangChain. Those belong to the real Week 5 project and Labs 1, 3 and 4.

## Risks

- `llama3.2:3b` may not follow tool calling well. It can ignore the tool, invent arguments or answer without calling anything. Step 7 measures this.
- Ollama's tool-calling reply may differ from other providers (for example, arguments arrive as an object, not a JSON string). The exact shape gets confirmed from a real reply in step 1, not from memory.

## Open questions

- [ ] Where the AI-assistance note lives: a file such as `Labs/week5/AI_LOG.md`, or only in the chat.
- [ ] Supervisor confirmation: a small database instead of the Week 3 API for the real Week 5 project.
