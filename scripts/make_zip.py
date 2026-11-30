"""Create a reproducible submission ZIP from the project root."""

from __future__ import annotations

import zipfile
from pathlib import Path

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


def main() -> None:
    TEMP_OUTPUT.unlink(missing_ok=True)
    with zipfile.ZipFile(TEMP_OUTPUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in iter_files():
            archive.write(path, path.relative_to(ROOT).as_posix())

    size = TEMP_OUTPUT.stat().st_size
    if size > MAX_BYTES:
        TEMP_OUTPUT.unlink(missing_ok=True)
        raise SystemExit(f"Archive is {size / 1024 / 1024:.2f} MB, above the 25 MB limit")

    TEMP_OUTPUT.replace(OUTPUT)
    count = len(list(iter_files()))
    print(f"Created {OUTPUT.name}: {count} files, {size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    main()
