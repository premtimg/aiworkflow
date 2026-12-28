---
name: honest-checks
description: "Finds the ways a change can make tests look green without being right: deleted or skipped tests, looser limits, hidden errors, fake proof. Use when reviewing any change, a helper's work, or before saying done."
---

# Honest checks

Read the change and list every place where the check was changed instead of the code. Listing is not accusing: each one needs a reason the
owner can read in the pull request.

| Look for | Examples |
|---|---|
| Test removed or switched off | deleted test, `skip`, `only`, `xfail` |
| Limit made easier | longer timeout, more retries, lower score, `== 3` changed to `> 0` |
| Expected result replaced | a snapshot or sample file changed together with the code it checks |
| Warning silenced | `# noqa`, `eslint-disable`, `@ts-ignore`, `type: ignore` |
| Check bypassed | `--no-verify`, `[skip ci]`, `continue-on-error` |
| Error swallowed | empty `catch`, `except: pass` |
| Code that knows it is being tested | `if CI`, `NODE_ENV === 'test'` in product code |
| Unfinished code | `TODO`, `NotImplementedError`, fixed sample answers |

Then ask:
- **Did it run?** "0 tests, exit 0" is not a pass. Name the number of tests.
- **Can it fail?** Break the code on purpose, or give it one known-bad input. A check that never fails proves nothing.
- **What does green NOT prove?** Say it in one line, for example: "payment was tested with a fake bank, not the real one".
- **Was it here before?** "Already broken" needs proof from the old version.
- A test with a stand-in never replaces a live check that was asked for. A helper's report is a claim: check what it touched.
- Finding nothing is a good result. Say what you looked at.

---
Idea from Garry Tan's gstack (github.com/garrytan/gstack, MIT), rewritten to work on its own. His version: the gate-integrity list.
