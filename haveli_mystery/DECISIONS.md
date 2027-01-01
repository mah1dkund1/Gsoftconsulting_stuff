# Decision log

Newest at the bottom. Each entry says what was decided and why.

## 1. Small base version first (2027-01-01)

One handwritten case, no database, no Docker. Time before the demo is short, and a handwritten case cannot come out broken while it is being shown. Everything cut is in `BACKLOG.md`.

## 2. The game lives in this repo (2027-01-01)

It is a folder next to the other projects, not a new repo and not inside the weekly lab folders.

## 3. The culprit is the nephew (2027-01-01)

Three solutions were considered: the phuppo using a hidden passage, the khansama using poison, and the nephew faking a locked door. The nephew was chosen. He is the obvious suspect because of his debt, so the other suspects also need believable motives.

## 4. The case is a JSON file, checked in two stages (2027-01-01)

Pydantic checks the shape, and `find_problems` checks the story. Keeping the case out of the code means a case generator could later produce the same file. `find_problems` returns every problem at once instead of stopping at the first.

Code can only check that three real clues are *listed* against the culprit. Whether they truly point to him is for a person to judge.

## 5. The solution is one separate object (2027-01-01)

Nothing outside `solution` says who did it, and all suspects have the same fields, so the culprit does not stand out. This makes it simple to leave the solution out of every prompt later.
