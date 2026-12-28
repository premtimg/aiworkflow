---
name: test-audit
description: "Finds tests that cost more than they protect and proposes which to remove or merge. Use when tests are slow, break on every small change, or repeat each other. Report only until the owner agrees."
---

# Test audit

Confidence counts, not the number of deleted tests. "None" is a good answer.

A test earns its place when you can say what behaviour it protects, which real mistake makes it fail, and why no other test catches that.

**Suspects:** no real assertion; compares something with itself; copies a list from the code; checks private details that users never see;
repeats another test; exists only for code nobody else calls.

**Always keep:** tests for money, privacy, login, deleting, database changes, public interfaces and past bugs. Slow alone is no reason to delete.

1. List the slowest tests and the ones changed most often in git.
2. For each suspect: what it protects, which stronger test covers that, and its history in git.
3. Prove it: break the code on purpose. If the other test fails too, this one is spare.
4. Show at most 10, best proof first, and wait for a yes. One batch per pull request, with a `Weakened-tests reason:` line.

---
Idea from Garry Tan's gstack (github.com/garrytan/gstack, MIT), rewritten to work on its own.
