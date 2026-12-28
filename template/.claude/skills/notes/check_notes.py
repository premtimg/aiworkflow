"""Lists broken [[links]] and pages missing from the index in docs/notes. usage: python check_notes.py [folder]"""
import re
import sys
from pathlib import Path


def problems(folder: Path) -> list[str]:
    pages = {p.stem.lower(): p.read_text(encoding="utf-8") for p in folder.rglob("*.md")}
    links = {name: {m.strip().lower() for m in re.findall(r"\[\[([^\]|#]+)", re.sub(r"`[^`]*`", "", text))} for name, text in pages.items()}
    broken = [f"{name}: [[{link}]] does not exist" for name, found in links.items() for link in sorted(found - set(pages))]
    lost = [f"{name}: not in index.md" for name in sorted(set(pages) - {"index", "log"} - links.get("index", set()))]
    return broken + lost


if __name__ == "__main__":
    found = problems(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/notes"))
    print("\n".join(found) or "notes OK")
    sys.exit(bool(found))
