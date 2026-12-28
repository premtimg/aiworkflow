# AI workflow kit

**Your AI coding agent says "done" when it isn't, makes a failing test easier, or pushes to main. This kit catches it.**

One command puts it into a project, new or existing. One command takes it out again. It works with **Claude Code, Codex, Gemini CLI and
Antigravity**, alone or mixed.

```
You:  ship it
AI:   wants to force-push the main branch
Kit:  refused. This rewrites or deletes the main branch. Push a branch and open a pull request.
AI:   vercel --prod
Kit:  asks YOU: this goes live or changes the live system. Allow?
AI:   Done, everything works!
Kit:  sent back. Code changed after the last passing test. Run it, or say NOT VERIFIED.
```

## Start

You need [Git](https://git-scm.com) and Python 3.9 or newer. Nothing else is installed.

```
git clone https://github.com/premtimg/ai-workflow-kit
python ai-workflow-kit/install.py my-app
```

(`python3` on Mac and Linux.) Then open your AI in `my-app` and say **next job**.

- Your own files are never overwritten. If the project already has a settings file, you see the change first and say yes or no.
  `CLAUDE.md` and `AGENTS.md` get one marked block at the end.
- At the end it starts the guard once and tells you honestly: `PROTECTION IS ON`, or `PROTECTION IS OFF` with the reason.
- The same command again is an update. `python ai-workflow-kit/install.py uninstall my-app` takes everything out. Your changes stay, and so does a git repository it started.

## What you get

| Problem | What the kit does |
|---|---|
| The AI pushes to main, wipes a database, deploys, deletes the whole project or something outside it | **Guard:** refuses, or asks you first |
| "Done!", but nothing was tested | **Done check:** sends the AI back once |
| A helper changes the test instead of the code | **Test lock:** the tests are off limits for helpers |
| Untested or unread code gets merged | **Merge check:** tests must have passed on exactly this commit, risky code needs a reader, a weaker test needs a reason |
| Every new chat starts from zero | **`NOW.md`:** say "next job" and the AI goes on. It tells you when to start a new chat |
| The AI guesses, over-builds, repeats mistakes | **Rules** on one page, 4 helpers and 11 short skills |

### Which AI gets what

| | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|
| Guard refuses | yes | yes, after you trust the project and then the hooks with `/hooks` | yes | yes |
| Guard asks you | yes | no: it refuses, and the AI shows you the command | no: same | yes |
| First job at the start of a chat | yes | yes | yes | yes |
| Done check, test lock, "start a new chat" hint | yes | not yet | not yet | not yet |
| Rules, `check.py`, `merge.py` | yes | yes | yes | yes |

One AI is enough. For risky code a fresh helper, a second AI or a person does the review.

## The ideas behind it

The rules and skills are our own words for how four people work with AI. One page each: what it is, when to use it, where the original is.

- [Andrej Karpathy](docs/people/andrej-karpathy.md): notes the AI keeps, improving by measuring, a council of AIs
- [Lauren Tan](docs/people/lauren-tan.md): prove it works, make a repeated mistake impossible
- [Matt Pocock](docs/people/matt-pocock.md): let the AI question you before it builds
- [Garry Tan](docs/people/garry-tan.md): test the idea before the code, "done" needs proof

They did not make this kit and do not endorse it.

## Optional skills

A skill is a page of instructions the AI reads when a job fits. We picked 254 from 24 sources: programming, design, video, marketing and more.
None is installed until you choose it.

```
python ai-workflow-kit/install.py skills my-app                       # choose from a list
python ai-workflow-kit/install.py skills my-app grill-me gsap-core    # or by name
```

They come straight from the author's own repo, at a fixed version, with licence and origin beside them. **We did not check them for safety.**
A skill is text your AI follows, and some bring scripts: read it first. Few are better than many. The whole list: [docs/SKILLS.md](docs/SKILLS.md).

## Settings: `.claude/kit.json`

| Field | Meaning | Example |
|---|---|---|
| `checks` | Your test commands, for `check.py` | `["npm test"]` |
| `protect_main` | `false` if you push to main on purpose | `true` |
| `prod_hosts` | Your live servers. Empty: every server counts as live | `["203.0.113.9"]` |
| `prod_sites` | Your public address: requests that change something there are asked | `["myapp.com"]` |
| `critical_paths` | More files that need a review | `["^src/orders/"]` |
| `guard` | Your own patterns to `deny`, `ask` or `allow`. `allow` must match the whole command | `{"allow": ["fly deploy --config test.toml"]}` |
| `chat_hints`, `chat_full_tokens` | The "start a new chat" hint, and from which size | `true`, `150000` |

Never put passwords in it. Try the guard yourself: `python my-app/.claude/kit/guard.py "terraform destroy"`

## What it cannot do

It is a seat belt, not a vault.

- **How far it is tested:** in Claude Code the guard was seen working in the real program. For Codex, Gemini CLI and Antigravity we tested the
  hook with their documented format, not yet a full session. Check it yourself once: ask your AI to run `npm run deploy` in an empty project.

- It reads the command, not what a script inside does. `python cleanup.py` can still delete everything.
- Deleting one folder inside the project (`rm -rf src`) is not stopped, nor is every way to change data in a database.
- An AI that really wants around it can find a way. Real locks: a protected main branch on GitHub, and a database login that can only read.
- The merge check believes the line "Reviewed by". It cannot see whether somebody really read the code.
- The done check goes by words and test output. It can miss an odd sentence.
- When a hook crashes or takes too long, most of these programs let the command through.

**Measured:** on 18,769 real commands from one developer's chats the guard stopped 3.4%, most of them real server work and direct merges.
It has not been measured on other people's work yet. If it annoys you or misses something, please open an issue with the command.

## Help to improve it

`python -m pytest -q tests`. A new guard rule needs one command it must stop and one similar command it must let through.

[MIT licence](LICENSE). Borrowed ideas and their licences: [THIRD_PARTY.md](THIRD_PARTY.md).
