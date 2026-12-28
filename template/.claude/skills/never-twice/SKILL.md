---
name: never-twice
description: "Turns a repeated mistake into something that makes it impossible. Use when the owner corrects you, when the same thing fails twice, or for 'why does this keep happening?'."
---

# Never twice

A rule in a text file is a wish. Build something that stops the mistake.

1. Name the kind of mistake, not the single case. Look in git and in earlier corrections: did it happen before? Once is an accident, twice is a kind.
2. Go down this list and stop at the first that works:
   1. **Make it impossible.** One place that owns the value, one way to do the job, the old way deleted.
   2. **Let the computer refuse it.** A type, a rule of the database, a lint rule whose message names the right way.
   3. **A test** that fails on the mistake.
   4. **A question** by the guard (`ask` in `.claude/kit.json`), for commands. The owner has to agree to it.
   5. **One sentence** in `CLAUDE.md`. Only when nothing above works.
3. **Prove it:** put the old mistake back and see that it is caught. Without this step you have built a decoration.
4. Clean up the places that still do it the old way, or say how many are left.
5. Tell the owner in two lines what is now impossible, and what is not.

Never build this for a mistake that has not happened.

---
Idea: Lauren Tan's `correct` ([pstack](https://github.com/cursor/plugins/tree/main/pstack), MIT), in our own words.
