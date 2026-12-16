#!/usr/bin/env python3
"""Build the distributable zip from vault-template/.

File names are stored NFC-normalized with the UTF-8 flag set, so Korean names
extract correctly on Windows. Empty folders are kept. Caches, OS metadata and
generated reports are left out.

Usage (from the package folder):
    python3 -B tools/make_zip.py
"""

from __future__ import annotations

import os
import sys
import unicodedata
import zipfile
from pathlib import Path

VERSION = "1.0"
PACKAGE = Path(__file__).resolve().parents[1]
SOURCE = PACKAGE / "vault-template"
OUTPUT = PACKAGE / f"Wiki-DB-starter-v{VERSION}.zip"
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", "__pycache__", "workspace.json", "workspace-mobile.json", ".gitkeep"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".tmp"}
GENERATED = ("_system/reports/wiki-index.md", "_system/reports/lint/")


def archive_name(path: Path) -> str:
    relative = path.relative_to(SOURCE.parent).as_posix()
    return unicodedata.normalize("NFC", relative)


def skipped(path: Path) -> bool:
    relative = path.relative_to(SOURCE).as_posix()
    if any(part in SKIP_NAMES for part in path.parts) or path.suffix in SKIP_SUFFIXES:
        return True
    return path.is_file() and any(relative == item or relative.startswith(item) for item in GENERATED)


def main() -> int:
    if not SOURCE.is_dir():
        print(f"not found: {SOURCE}", file=sys.stderr)
        return 2
    files = folders = 0
    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for current, directories, names in os.walk(SOURCE):
            directories.sort()
            here = Path(current)
            if skipped(here):
                directories[:] = []
                continue
            archive.writestr(archive_name(here) + "/", "")
            folders += 1
            for name in sorted(names):
                path = here / name
                if skipped(path):
                    continue
                archive.write(path, archive_name(path))
                files += 1
    print(f"{OUTPUT.name}: {files} files, {folders} folders, {OUTPUT.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
