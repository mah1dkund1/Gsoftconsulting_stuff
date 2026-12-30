# v0 on the holdout cases

`llama3.2:3b`, 3 runs per case. Prompt file: `prompts/v0.txt` (empty: no system message).

**Passed 14 of 18 runs (78%).**

| Case | Kind | Question | Passed |
|---|---|---|---|
| h01 | lookup | List Hina's tasks. | 3 of 3 |
| h02 | lookup | What does Ahmar need to do? | 3 of 3 |
| h03 | two people | Tell me what Sara and Hina are working on. | 3 of 3 |
| h04 | no tool | Thanks, that's all! | 0 of 3 |
| h05 | nobody | What tasks does Omar have? | 3 of 3 |
| h06 | lookup | whats on bilals plate | 2 of 3 |

## Runs that failed

- h04 run 1: searched for ['sara'], expected [] | searched: Sara | answer: You have two tasks assigned to Sara. The first task is to book the client demo, which is due on March 24. The second task is to update the onboarding docs, but there is no due date specified.
- h04 run 2: searched for ['sara'], expected [] | searched: Sara | answer: You have two tasks assigned to you, Sara. The first task is to book the client demo, which is due on March 24. The second task is to update the onboarding docs, but there is no due date specified. Wou
- h04 run 3: searched for ['sara'], expected [] | searched: Sara | answer: Here are the tasks assigned to Sara:  * Book the client demo: Due on March 24 * Update the onboarding docs: No due date assigned
- h06 run 3: the answer does not mention ['checkout'] | searched: Bilal | answer: Bilal's plate appears to have the following items:  1. A sandwich 2. A side of fries 3. A salad with grilled chicken 4. A slice of pizza
