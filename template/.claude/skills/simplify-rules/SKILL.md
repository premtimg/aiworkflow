---
name: simplify-rules
description: "Goes through rules, hooks, checks and skills and decides for each: keep, narrow or remove. Use when chats load too much text, a hook gives false alarms, or work feels slow from process."
---

# Simplify the rules

Report first. Change nothing until the owner agrees.

1. Measure what loads in every chat: `CLAUDE.md`, rules, memory index, skill descriptions. Goal: under 16,000 characters for the rules.
2. For each rule, hook, check and skill, answer: what does it cost (text, minutes, false alarms)? Which harm does only this prevent? Did that
   harm ever happen? What else would catch it?
3. Give one verdict:
   - **Keep:** protects money, privacy, live data or something that cannot be undone, even if it is rare.
   - **Narrow:** right idea, too wide. Load it only for the files it is about.
   - **Remove:** the harm is small, easy to undo and caught elsewhere; or the AI does it anyway without being told.
   - **Unknown:** keep it and say what would settle it.
4. A rule a script can check becomes a script. Remove the text only after the script has caught a real past mistake.
5. Show a table with every removed line and where it lives now.
6. For a skill: do the same job with and without it. No difference means it can go.

---
Idea from Garry Tan's gstack (github.com/garrytan/gstack, MIT), rewritten to work on its own. His version: `complexity-killer`. The sorting of rules comes from Lauren Tan's `no-prose`.
