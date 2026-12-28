---
name: notes
description: "Keeps a project's knowledge in linked notes that stay true: add what was learned, look things up before asking, clean up monthly. Use when something lasting is learned, before research, or when the notes cleanup is due."
---

# Notes

Three layers: **sources** (documents, links, chats: never changed), **notes** (`docs/notes/`, written by the AI, one subject per page) and
**rules** (`CLAUDE.md`). The owner brings sources and asks; the AI does the bookkeeping. The folder also opens in Obsidian.

**Add** when something is learned that a later chat needs: a decision, a fact about a customer or service, a trap.
- Update every page it touches, not only a new one. Link pages as `[[page-name]]`.
- Write the date and the source. "True on 2027-01-05" beats "now".
- When something changed, mark the old line `replaced on <date>` with the reason.
- Add the page to `index.md` (one line) and one line to `log.md`: `2027-01-05 | add | what`.
- Leave out what git or the code already says, and never write passwords or customers' private data.

**Look up** before research or a question to the owner: read `index.md`, then only the pages that fit. A good answer that took work becomes a page.
Notes can be old: check a fact before you act on it.

**Clean up monthly**, or when the owner asks:
1. `python .claude/skills/notes/check_notes.py` (or `python3`) lists broken links and pages missing from the index.
2. Look for pages that contradict each other, claims that are no longer true, doubles, and questions still open.
3. Fix what is clear; ask the owner about the rest in one list.
4. Add to `log.md`: `2027-02-01 | cleanup | what changed`.

---
Idea from Andrej Karpathy's llm-wiki note (gist.github.com/karpathy/442a6bf555914893e9891c11519de94f), in our own words.
