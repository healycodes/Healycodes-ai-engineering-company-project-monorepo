#!/usr/bin/env python3
"""Check that memory-bank/ is complete, consistent and up to date.

Acceptance-criteria checker for the update-memory-bank skill
(.agents/skills/update-memory-bank/SKILL.md). Standard library only.

Usage (from anywhere inside the repository):
    python3 .agents/skills/update-memory-bank/scripts/check_memory_bank.py [--base main]

Exit code 0 when every check passes, 1 when any check fails.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

REQUIRED_FILES = [
    "projectbrief.md",
    "productContext.md",
    "systemPatterns.md",
    "techContext.md",
    "progress.md",
]
PLACEHOLDER_RE = re.compile(r"\b(TODO|TBD|FIXME|XXX)\b|lorem ipsum|<placeholder>|\[fill in", re.IGNORECASE)
DATE_RE = re.compile(r"^Last updated: (\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
CODE_RE = re.compile(r"`([^`\s]+)`")
# A line that describes something that does not exist yet may cite its future path.
PLANNED_RE = re.compile(r"planned|not created yet|once it exists|not merged", re.IGNORECASE)


def git(repo: Path, *args: str) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def repo_root() -> Path:
    here = Path(__file__).resolve().parent
    out = subprocess.run(
        ["git", "-C", str(here), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, check=False,
    )
    if out.returncode == 0:
        return Path(out.stdout.strip())
    return here.parents[3]


def changed_files(repo: Path, base: str) -> set[str]:
    files: set[str] = set()
    merge_base = git(repo, "merge-base", base, "HEAD")
    if merge_base:
        files.update(git(repo, "diff", "--name-only", merge_base[0], "HEAD"))
    files.update(git(repo, "diff", "--name-only", "HEAD"))  # staged and unstaged
    files.update(git(repo, "ls-files", "--others", "--exclude-standard"))
    return files


def looks_like_repo_path(token: str, top_level: set[str]) -> bool:
    if any(ch in token for ch in "*<>{}$=|") or "://" in token or token.startswith("@"):
        return False
    cleaned = token[2:] if token.startswith("./") else token
    first = cleaned.split("/")[0]
    if not first or first not in top_level:
        return False
    return "/" in cleaned or cleaned.endswith(".md")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="main", help="base branch to compare against (default: main)")
    args = parser.parse_args()

    repo = repo_root()
    bank = repo / "memory-bank"
    today = dt.date.today()
    failures: list[str] = []
    results: list[tuple[str, bool, list[str]]] = []

    def record(name: str, problems: list[str]) -> None:
        results.append((name, not problems, problems))
        failures.extend(problems)

    # AC1 - required files exist and are not empty
    problems = []
    for name in REQUIRED_FILES:
        path = bank / name
        if not path.is_file():
            problems.append(f"missing memory-bank/{name}")
        elif not path.read_text(encoding="utf-8").strip():
            problems.append(f"memory-bank/{name} is empty")
    record("AC1 required files exist", problems)

    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(bank.glob("*.md"))} if bank.is_dir() else {}

    # AC2 - heading and a valid, non-future "Last updated" date
    problems = []
    for name, text in files.items():
        if not text.lstrip().startswith("# "):
            problems.append(f"{name}: first line must be a '# ' heading")
        match = DATE_RE.search(text)
        if not match:
            problems.append(f"{name}: missing 'Last updated: YYYY-MM-DD' line")
            continue
        try:
            date = dt.date.fromisoformat(match.group(1))
        except ValueError:
            problems.append(f"{name}: invalid date {match.group(1)}")
            continue
        if date > today:
            problems.append(f"{name}: 'Last updated' {date} is in the future")
    record("AC2 headings and dates", problems)

    # AC3 - no placeholder text
    problems = []
    for name, text in files.items():
        for number, line in enumerate(text.splitlines(), 1):
            if PLACEHOLDER_RE.search(line):
                problems.append(f"{name}:{number}: placeholder text: {line.strip()[:80]}")
    record("AC3 no placeholders", problems)

    # AC4 - relative links resolve
    problems = []
    for name, text in files.items():
        for target in LINK_RE.findall(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            if not (bank / target.split("#")[0]).resolve().exists():
                problems.append(f"{name}: broken link {target}")
    record("AC4 links resolve", problems)

    # AC5 - repo paths cited in backticks exist, unless the line says they are planned
    problems = []
    top_level = {p.name for p in repo.iterdir() if p.name != ".git"} | {
        "uis", "services", "agents", "skills", "mcps", "data", "workflows",
        "packages", "shared", "docs", "infra", "scripts", "internal",
    }
    for name, text in files.items():
        for number, line in enumerate(text.splitlines(), 1):
            if PLANNED_RE.search(line):
                continue
            for token in CODE_RE.findall(line):
                if looks_like_repo_path(token, top_level):
                    rel = token[2:] if token.startswith("./") else token
                    if not (repo / rel.rstrip("/")).exists():
                        problems.append(f"{name}:{number}: path does not exist: {token}")
    record("AC5 cited paths exist", problems)

    # AC6 - progress.md is updated whenever the branch changes anything else
    problems = []
    changed = changed_files(repo, args.base)
    others = sorted(f for f in changed if not f.startswith("memory-bank/"))
    branch = (git(repo, "branch", "--show-current") or [""])[0]
    progress = files.get("progress.md", "")
    if others and "memory-bank/progress.md" not in changed:
        problems.append(
            f"{len(others)} file(s) changed outside memory-bank/ but progress.md was not updated "
            f"(e.g. {others[0]})"
        )
    if others and branch and branch != args.base and f"`{branch}`" not in progress:
        problems.append(f"progress.md does not mention the current branch `{branch}`")
    record("AC6 progress.md reflects this branch", problems)

    for name, ok, details in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        for detail in details:
            print(f"       - {detail}")
    print()
    print("Memory bank check: " + ("PASSED" if not failures else f"FAILED ({len(failures)} problem(s))"))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
