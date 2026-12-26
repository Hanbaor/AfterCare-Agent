"""Verify that internal relative Markdown links across tracked documentation resolve."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
# Local-only runtime artifacts intentionally excluded from Git.
ALLOWED_LOCAL_PREFIXES = (".runtime/", "../.runtime/", "../../.runtime/")


def tracked_markdown_files():
    out = subprocess.check_output(
        ["git", "ls-files", "*.md"], cwd=ROOT, text=True
    ).splitlines()
    return [ROOT / rel for rel in out if (ROOT / rel).is_file()]


def main():
    broken = []
    for md in tracked_markdown_files():
        text = md.read_text(encoding="utf-8")
        # Strip fenced code blocks to avoid false positives on example snippets.
        cleaned = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        for match in LINK_RE.finditer(cleaned):
            raw = match.group(1).strip()
            if not raw or re.match(r"^(https?://|mailto:|#)", raw):
                continue
            target = raw.partition("#")[0].strip()
            if not target or target.startswith(ALLOWED_LOCAL_PREFIXES):
                continue
            resolved = (md.parent / target).resolve()
            if not resolved.exists():
                broken.append((str(md.relative_to(ROOT)), raw))
    if broken:
        for src, target in broken:
            print(f"BROKEN LINK: {src} -> {target}", file=sys.stderr)
        return 1
    print(f"All internal Markdown links verified ({len(tracked_markdown_files())} files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
