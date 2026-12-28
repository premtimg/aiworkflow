# aiworkflow

*by [Premtim Gashi](https://github.com/premtimg)*

**Tell your AI what you want. It makes a plan, builds it part by part with a crew of helpers, checks its own work, remembers what it learned, and
tells you when to start a fresh chat.**

This is the workflow we build our own product with, every day, with several AIs. We took it out of that project and made it easy to use in
yours. You don't need to know any special commands. You just talk to your AI.

Works with **Claude Code, Codex, Gemini CLI and Antigravity**. One of them is enough, and mixing them is fine.

## What it feels like

> **You:** I want customers to be able to book a table on my website.
>
> **AI:** Here is the map. 1. The booking form. 2. Saving bookings and blocking full tables. 3. The confirmation mail. 4. A page where you
> see all bookings. I leave out online payment for now. OK?
>
> **You:** yes
>
> **AI:** *(builds part 1, tests it, does part 2 with a helper)* Part 2 of 4 is done and saved. You can try it at /book. This is a good moment
> for a fresh chat: type /clear and say **continue**.
>
> **You:** continue
>
> **AI:** Two of four parts are done. Next is the confirmation mail. *(goes on)*

Something small? Just ask, and it does it. No plan, no ceremony.

## Start

You need [Git](https://git-scm.com) and Python 3.9 or newer.

```
git clone https://github.com/premtimg/aiworkflow
python aiworkflow/install.py my-app
```

On Mac and Linux, write `python3`. `my-app` is your project's folder, new or existing.

Then open your AI in that folder and tell it what you want to build. That's all.

Your files stay yours: nothing of yours is overwritten, and if you already have AI settings, you see the change before it happens. Don't like it?
`python aiworkflow/install.py uninstall my-app` takes it out again.

## What you get

| | |
|---|---|
| **A plan for big things** | The AI maps your wish into parts, works through them, and ticks them off in `PLAN.md` |
| **No lost work between chats** | It tells you when a fresh chat is a good idea. You say "continue" and it knows where it was |
| **A memory** | Decisions, traps and what you like go into short linked notes in `docs/notes`. Every new chat gets the list. You can open the folder in [Obsidian](https://obsidian.md) |
| **Fewer wasted tokens** | Fresh chats instead of endless ones, smaller models for simple jobs, helpers that read a lot and report a little |
| **Helpers** | It gives bigger parts to other agents: one builds, one checks, one reads risky code with fresh eyes, one researches |
| **"Done" means done** | It has to test before it says "done", and helpers cannot change the tests to pass them |
| **A guard** | It stops the AI, or asks you, before it force-pushes, goes live, wipes a database or deletes your project |
| **Good habits** | It asks when something is unclear, keeps it simple, admits what it did not check, and learns from your corrections |

## Where the ideas come from

We learned from four people and kept what worked for us. Each page says what the idea is, when it helps and where to find the original.

- [Andrej Karpathy](docs/people/andrej-karpathy.md): let the AI keep notes, improve by measuring, ask several AIs
- [Lauren Tan](docs/people/lauren-tan.md): prove that it works, and never make the same mistake twice
- [Matt Pocock](docs/people/matt-pocock.md): let the AI question you before it builds
- [Garry Tan](docs/people/garry-tan.md): test the idea before you write code

This is our version of their ideas. They are not involved in this kit.

## Pick extra skills

A skill teaches your AI one thing: designing a page, making a launch video, writing better text, SEO. We picked 254 from their authors. None is
installed until you choose it.

```
python aiworkflow/install.py skills my-app              # choose from a list
python aiworkflow/install.py skills my-app grill-me     # or by name
```

[See them all](docs/SKILLS.md). They come straight from their authors. A skill is text your AI follows, so have a look at it before you use it, and
take the few you need.

## Good to know

- The guard is a seat belt, not a vault. Keep backups, and [read what it does not catch](docs/GUARD.md).
- Codex asks you once to trust the project and its hooks (type `/hooks`). Until then the guard is off there.
- The automatic "test before you say done" check and the fresh-chat reminder run in Claude Code. The other AIs get the same rules in writing.
- Settings, and which AI supports what: [docs/SETTINGS.md](docs/SETTINGS.md).

Something annoys you or doesn't work? Please [open an issue](https://github.com/premtimg/aiworkflow/issues). [MIT licence](LICENSE), with
[thanks to others](THIRD_PARTY.md).
