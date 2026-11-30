"""Create a reproducible submission ZIP from the project root."""

from __future__ import annotations

import zipfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "ai-master-submission.zip"
TEMP_OUTPUT = ROOT / "ai-master-submission.zip.tmp"

MAX_BYTES = 25 * 1024 * 1024
EXCLUDED_DIRS = {
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    ".mypy_cache",
}
EXCLUDED_NAMES = {".env", "game.db", "game.sqlite", "game.log"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".log", ".tsbuildinfo", ".zip"}


def should_exclude(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    # Keep .git history, but omit worktree metadata and reflogs that contain
    # machine-local absolute paths and host-specific process identifiers.
    if relative.parts[:2] in {(".git", "worktrees"), (".git", "logs")}:
        return True
    if any(part in EXCLUDED_DIRS for part in relative.parts[:-1]):
        return True
    if path.name in EXCLUDED_NAMES:
        return True
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    return path == OUTPUT or path == TEMP_OUTPUT


def iter_files():
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and not should_exclude(path):
            yield path


REQUIRED_ENTRIES = {
    ".env.example",
    ".git/HEAD",
    "AI_LOG.md",
    "BRIEF.md",
    "DECISIONS.md",
    "DEMO_SCRIPT.md",
    "Makefile",
    "README.md",
    "RULES.md",
    "backend/app/main.py",
    "eval_results.json",
    "frontend/dist/index.html",
    "world.yaml",
}
REQUIRED_PREFIXES = ("backend/tests/", "eval/", "frontend/src/", "scripts/")


def _is_forbidden(name: str) -> bool:
    return (
        name == ".env"
        or name.startswith(("node_modules/", "__pycache__/", ".pytest_cache/", ".venv/", ".mypy_cache/"))
        or "/node_modules/" in name
        or "/__pycache__/" in name
        or name.startswith((".git/logs/", ".git/worktrees/"))
        or name.endswith((".db", ".sqlite", ".log", ".pyc", ".pyo", ".tsbuildinfo", ".zip"))
    )


def verify_temp(size: int) -> int:
    """Validate the candidate archive before replacing any existing submission."""
    if size > MAX_BYTES:
        raise SystemExit(f"Archive is {size / 1024 / 1024:.2f} MB, above the 25 MB limit")

    with ZipFile(TEMP_OUTPUT) as archive:
        names = set(archive.namelist())
        bad_entry = archive.testzip()
        if bad_entry is not None:
            raise SystemExit(f"Archive failed CRC check at {bad_entry}")

    missing = sorted(REQUIRED_ENTRIES - names)
    if missing:
        raise SystemExit(f"Archive is missing required entries: {', '.join(missing)}")

    missing_prefixes = [
        prefix for prefix in REQUIRED_PREFIXES if not any(name.startswith(prefix) for name in names)
    ]
    if missing_prefixes:
        raise SystemExit(f"Archive is missing required directories: {', '.join(missing_prefixes)}")

    forbidden = sorted(name for name in names if _is_forbidden(name))
    if forbidden:
        raise SystemExit(f"Archive contains forbidden entries: {', '.join(forbidden[:10])}")
    return len(names)


def main() -> None:
    TEMP_OUTPUT.unlink(missing_ok=True)
    with ZipFile(TEMP_OUTPUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in iter_files():
            archive.write(path, path.relative_to(ROOT).as_posix())

    size = TEMP_OUTPUT.stat().st_size
    count = verify_temp(size)
    TEMP_OUTPUT.replace(OUTPUT)
    print(f"Verified {OUTPUT.name}: {count} files, {size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    main()
