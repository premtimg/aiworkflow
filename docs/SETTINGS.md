# Settings

You can use the kit without touching any of this. The file is `.claude/kit.json` in your project. Never put passwords in it.

| Field | Meaning | Example |
|---|---|---|
| `checks` | Your test commands. The installer fills in what it recognises | `["npm test"]` |
| `protect_main` | `false` if you push to main on purpose | `true` |
| `prod_hosts` | Your live servers. Empty: every server counts as live | `["203.0.113.9"]` |
| `prod_sites` | Your public address: the AI asks before it changes something there | `["myapp.com"]` |
| `critical_paths` | More files that need a review before a merge | `["^src/orders/"]` |
| `guard` | Your own patterns to `deny`, `ask` or `allow`. `allow` must match the whole command | `{"allow": ["fly deploy --config test.toml"]}` |
| `chat_hints` | `false` switches off the fresh-chat reminder | `true` |
| `chat_full_tokens` | From which size a chat counts as long | `150000` |

## Which AI supports what

| | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|
| Plan, rules, notes | yes | yes | yes | yes |
| A new chat knows the plan | yes | yes, after you trust the hooks | yes | yes |
| Guard | stops and asks | stops, after you trust the hooks | stops | stops and asks |
| "Test before you say done" check, test lock, fresh-chat reminder | automatic | as a written rule | as a written rule | as a written rule |

The installer connects Claude Code and the AIs it finds on your computer. To choose yourself: `python install.py my-app --ai claude,codex`.

## Two tools

- `python .claude/kit/check.py` runs your test commands and remembers the result for this commit.
- `python .claude/kit/merge.py 12` merges pull request 12 when its tests passed, risky code was read by someone else, and no test was made weaker
  without a reason. Your AI uses both by itself.

## Help to improve the kit

`python -m pytest -q tests`. A new guard rule needs one command it must stop and one similar command it must let through.
