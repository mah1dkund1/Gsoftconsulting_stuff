# v4 on the holdout cases

`llama3.2:3b`, 3 runs per case. Prompt file: `prompts/v4.txt`.

**Passed 15 of 18 runs (83%).**

| Case | Kind | Question | Passed |
|---|---|---|---|
| h01 | lookup | List Hina's tasks. | 3 of 3 |
| h02 | lookup | What does Ahmar need to do? | 3 of 3 |
| h03 | two people | Tell me what Sara and Hina are working on. | 3 of 3 |
| h04 | no tool | Thanks, that's all! | 0 of 3 |
| h05 | nobody | What tasks does Omar have? | 3 of 3 |
| h06 | lookup | whats on bilals plate | 3 of 3 |

## Runs that failed

- h04 run 1: searched for ['sara'], expected [] | searched: Sara | answer: Sara has two tasks: "Book the client demo" due on March 24, and "Update the onboarding docs" with no due date.
- h04 run 2: searched for ['sara'], expected [] | searched: Sara | answer: Sara has the tasks "Book the client demo" and "Update the onboarding docs".
- h04 run 3: searched for ['sara'], expected [] | searched: Sara | answer: Sara has two tasks: "Book the client demo" which is due on March 24, and "Update the onboarding docs" with no due date.
