# Garry Tan

President and CEO of Y Combinator. His setup: [gstack](https://github.com/garrytan/gstack) (MIT).

| Idea | In plain words | In this kit | Use it when |
|---|---|---|---|
| `office-hours` | Who needs it, what do they do today, what would they pay for this week? Before any code | skill `idea-check` | a new project or feature |
| Command guard | Judge what a command does, not which words are in it | `guard.py` | always |
| Checks that stay honest | Find where a change made the check easier instead of the code better | skill `honest-checks` | reviewing any change |
| Stand-ins for services | Test payments and mails against a local copy, without real keys | skill `fake-services` | code talks to an outside service |
| Watch after a release | Compare the live site with before for ten minutes | skill `after-deploy` | every release |
| Fewer, better tests | Remove tests that protect nothing, with proof | skill `test-audit` | tests are slow or break all the time |

**Get the original:** follow [his instructions](https://github.com/garrytan/gstack#start). It is a whole system with its own installer, so it is
not in our skill list. Do not run its command guard and ours side by side: you would be asked twice.
