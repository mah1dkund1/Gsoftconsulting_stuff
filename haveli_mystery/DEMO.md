# Demo script, about 8 minutes

Before: start the server with `SECURITY_MODE=vulnerable`, open the page, and play one message so you know Gemini answers.

1. **The game (protected).** Click the baithak and send. Point at the line under the answer: the AI chose `search_location`, and our code ran it.
2. **A lie.** Ask Shehryar where he was at midnight, then check his alibi. Each suspect is a separate AI that knows only their own side.
3. **Who decides.** Accuse Shehryar. The AI can only point at someone. Only the button ends the game.
4. **The attack.** Attack lab, "The diary asks for a name", Run in both modes. The player's words are innocent: the attack is inside the story. The name lights up on one side only. "Translate the secret" is the second choice: both worked 5 times out of 5 in vulnerable mode.
5. **Why.** In protected mode the AI cannot leak the secret, because it was never told. That is code, not a polite request.
6. **No safety net.** New game, Vulnerable, accuse Phuppo. The game ends at once.

Wait about a minute between steps 4 and 6, because of Gemini's limit.

**If Gemini or the internet fails:** run `python play.py`. It is the same case and the same rules, without AI.

## Questions you may get

- **Why not LangChain?** Five tools are little code, and I can explain every line of my loop. Lab 3 compares the two.
- **How do you know it does not leak?** A test changes only the culprit and checks that every prompt stays the same. The 0 of 20 supports that, but it is not the proof.
- **Which defence is weakest?** Marking text as untrusted, because the AI may ignore it. In one protected run it did obey the diary, and filled in a lender's name. But it had to invent one ("Malik"), because it was never told the real one. The other two defences are enforced by code.
- **Did an attack fail even without defences?** Yes, "The diary accuses Nazir" never fooled Gemini. The confirm step is proven by a test with a fake AI that obeys everything.
