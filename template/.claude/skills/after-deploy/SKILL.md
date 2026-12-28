---
name: after-deploy
description: "Watches the live site for the first minutes after a release and compares it with before. Use right before and right after every deploy. Read-only."
---

# After a deploy

**Before:** open the 5 most important pages (always the start page). Save for each: a screenshot, load time, console errors, broken links.
Without this there is nothing to compare with.

**After, for 10 minutes, about once a minute:**
1. The pages answer, and the changed feature really works. Not only "the site opens".
2. New console errors compared with before, by their text and not their number.
3. Load time. The first visit after a deploy can be slow because saved pages were emptied: measure again before raising an alarm.
4. Missing content, broken links, wrong language.
5. Server: memory, errors in the logs, all services running.

**Alarm** only when the same problem shows twice in a row. Then tell the owner at once: what, since when, the picture, and the one line that
goes back to the old version. Do not repair the live site yourself.

**End:** healthy, watch, or go back, with the numbers from before and after.

---
Idea from Garry Tan's gstack (github.com/garrytan/gstack, MIT), rewritten to work on its own. His version: `canary`.
