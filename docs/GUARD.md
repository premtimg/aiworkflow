# The guard

It looks at every command before the AI runs it. Most pass without you noticing. It has two answers besides that:

- **No, there is a better way.** Pushing to the main branch, rewriting it, merging without tests. The AI is told what to do instead.
- **Ask the owner.** Going live, emptying a database, deleting the project, losing work that is not saved, changing the guard itself. Codex and
  Gemini CLI have no way to ask you, so there the AI is refused and shows you the command to run yourself.

Try it: `python my-app/.claude/kit/guard.py "terraform destroy"`. Your own exceptions go into [the settings](SETTINGS.md).

## What it does not catch

- What a script does inside. `python cleanup.py` can still delete everything.
- Deleting one folder inside your project (`rm -rf src`), and every way there is to change data in a database.
- An AI that really tries to get around it. For things that must never happen, use real locks as well: protect the main branch on GitHub, and
  give the AI a database login that can only read.
- When a hook crashes or takes too long, most of these programs let the command through.

The merge check (`merge.py`) believes the line "Reviewed by". It cannot see whether somebody really read the code.

## How far it is tested

Automatic tests run on Windows, macOS and Linux for every change. In Claude Code we have also watched the guard stop a command in the real program.
For Codex, Gemini CLI and Antigravity we tested the guard with their documented format, not yet in a full session. A quick check: ask your AI to
run `npm run deploy` in an empty project. It should be stopped or ask you.
