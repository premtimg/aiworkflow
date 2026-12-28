---
name: improve-by-measuring
description: "Improves one number step by step: change one thing, measure, keep it or undo it. Use for speed, cost, accuracy, size or prompt quality, also for a run without the owner."
---

# Improve by measuring

**Agree first:** the one number, how it is measured, which files may change, how long one try may take, and when to stop (a goal, a number
of tries or a time). The measuring script and its test data are off limits: changing them is cheating.

1. New branch. Measure the present state 3 times: the spread between them is noise.
2. One idea, one change, one commit.
3. Measure the same way. Send long output to a file and read only the result.
4. Better by more than the noise, and all tests pass: keep. Otherwise undo it with a revert commit.
5. Same result with less code: keep. A tiny gain with ugly code: undo.
6. Write a row for every try, also the failed ones: `commit, number, kept or undone, what was tried`.
7. A try that takes twice the agreed time is stopped and counts as failed.
8. Three failed tries in a row: read the code again and try something different in kind, not the same thing a bit stronger.

At the end, measure the start and the result once more on data that was not used before. Report both numbers, what helped, and what did not.
Without the owner present: never spend money, touch the live site or go past the agreed stop.

---
Idea from Andrej Karpathy's autoresearch (github.com/karpathy/autoresearch), in our own words.
