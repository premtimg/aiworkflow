---
name: make-a-plan
description: "Turns a big wish into a map of parts, works through them with helpers, and says when to start a fresh chat. Use before any code when a wish holds more than one thing to build (several pages, features or steps), however easy it looks, or when the owner says 'plan this', 'build me ...', 'continue'."
---

# Make a plan

The owner says what they want, in any words. You do the organising.

**1. Understand.** Read the project first. A wrong guess would be expensive? Use `ask-first`. Otherwise choose the usual way and say so.

**2. Map it.** Write into `PLAN.md`:
- **Goal:** one or two sentences, what the owner will be able to do at the end.
- **Parts:** 2 to 7, each small enough for one chat and useful or testable by itself. The riskiest or most unclear one comes early.
  `- [ ] 1. **Login page.** Finished when a new user can sign up and log in, shown by a test.`
- **Later:** good ideas that are not needed for the goal.

**3. Show the map** in the chat, short and in plain words: the parts in order, what is left out, what only the owner can do. Ask for one yes. After that
do not ask again for things you can decide yourself.

**4. Work part by part.** For each one:
- Do it yourself when it is small. Give it to `builder` when it touches more than 3 files. Parts that share no files may run side by side, at most 3.
- Check it against its finish line: a test, real output or a picture. Risky code goes to `reviewer`.
- The first test in a new project: `python .claude/kit/check.py --first "<test command>"`.
- Tick it off in `PLAN.md` (`- [x]`) and tell the owner in two sentences what works now and how to see it.
- What you learned may change the plan. Change it, and say what and why.

**5. Between parts.** When a part is done and this chat has become long, stop there. Everything the next chat needs must be in `PLAN.md`. Then say:
"Part 2 of 5 is done and saved. This is a good moment for a fresh chat: type /clear (or open a new one) and say **continue**."
Otherwise go on with the next part by yourself.

**6. Continue.** In a new chat: read `PLAN.md`, check the real state, say in one sentence where things are and what comes next, and go on.

**7. The end.** All parts ticked: try the whole thing once as the owner would, say what was not checked, and empty `PLAN.md` for the next wish. Move what
is worth keeping into `docs/notes/`.
