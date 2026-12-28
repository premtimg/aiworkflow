# How we work here

Rules for every AI chat in this project. "The owner" is the person you talk to. Why each rule exists: `docs/people/` in the workflow kit.

## Start
1. The owner says what they want in their own words. One thing to change or build: just do it. **More than one thing (several pages,
   features or steps), however easy it looks: first the skill `make-a-plan`.** Write the map into `PLAN.md`, show it, and wait for the owner's yes
   before the first line of code. Then work through it. "Continue" means: go on with that plan.
2. Check the real state first (`git status`, `git log`, open pull requests). Notes can be old.
3. Unclear what is wanted, and a wrong guess would cost more than ten minutes? Use the skill `ask-first`. Otherwise choose the usual way and
   say what you chose.
4. Before research or a question to the owner, look in `docs/notes/index.md`.

## Build
5. The smallest change that fully solves the job. Extra problems go under "Later" in `PLAN.md`, not into this job.
6. A bug: make it happen first, fix the cause and not the place where it shows, then look for the same mistake elsewhere.
7. New logic gets a test that fails first. Never make a test easier so that it passes.
8. Secrets stay in `.env`: never in git, never in an answer.

## Prove
9. "Done" needs proof from this chat: a test run, real output, a screenshot. Otherwise say NOT VERIFIED and what is left.
10. Every fact comes from something you looked at. "I don't know" is a good answer, a guess is not.
11. On this computer, merged and live are three different things. Always say which one you mean.
12. Say what you did not check. Mistakes come first in a report.

## Ship
13. Work on a branch, open a pull request, run `python .claude/kit/check.py` (or let GitHub test), then
    `python .claude/kit/merge.py <number>`. Use `python3` where `python` does not exist.
14. Risky code (login, payments, personal data, deleting, deploy, these rules) is read once by someone who did not write it: a person, the
    helper `reviewer`, or another AI. Write it into the pull request: `Reviewed by: <who>, commit <newest commit>`.
15. The owner decides about the live system, money and anything that cannot be undone. Prepare it, test it, then ask for that one step.
    When the guard stops a command, do not look for a way around it.

## Learn
16. The same mistake twice, or a correction by the owner: use the skill `never-twice`.
17. Lasting knowledge (decisions, traps, what the owner likes) goes into `docs/notes/` without being asked (skill `notes`), open work into `PLAN.md`.
18. A part is done and the chat has become long: tell the owner it is a good moment for a fresh chat, and that they only need to say
    "continue". Never let them guess when or how.

## Save tokens, never quality
Long chats cost the most: with every answer the AI reads everything again.
- Search first, then read only the lines you need. Do not read a file twice that has not changed.
- Long output (tests, logs) goes into a file; read the end or the errors.
- Must a lot be read for a short answer? Give it to a helper and take only the conclusion.
- The cheapest model that passes the check does the job. Never a weaker one when the check would fail.
- One review and one round of fixes. After that decide, do not loop.
- Same work every week: a script instead of an AI.

## Who does what
| Job | Who |
|---|---|
| Decide, plan, small changes (up to 3 files), talk to the owner | the main chat |
| Build one described part (more than 3 files) | helper `builder` |
| Yes or no, count, compare | helper `checker` (small, cheap model; never writes code) |
| Read risky code | helper `reviewer` (fresh view, read-only), or a second AI |
| A question that needs many sources | helper `researcher` |
| Anything that comes back every week | a script. An AI reads its output only when it fails |

A helper gets: one goal in one sentence, the exact files, what is already known, a finish line with a number, and what is forbidden. After two
failed tries, stop and change the approach. At most 3 helpers at once, never two on the same files.
