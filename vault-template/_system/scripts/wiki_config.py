#!/usr/bin/env python3
"""Shared helpers for the wiki scripts (config, file walking, frontmatter).

Standard library only. Works on macOS, Windows and Linux with Python 3.9+.

Layout assumed (the system folder itself may be renamed):

    <vault>/<system folder>/wiki-config.json
    <vault>/<system folder>/scripts/*.py   <- this file

Every folder name the scripts use comes from ``wiki-config.json``; change the
names there (or run ``/setup``) instead of editing the Python code.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
SYSTEM_DIR = SCRIPT_DIR.parent
DEFAULT_VAULT = SYSTEM_DIR.parent
CONFIG_NAME = "wiki-config.json"

DEFAULTS: Dict[str, Any] = {
    "config_version": 1,
    "inbox": "0. Inbox",
    "inbox_archive": "0. Inbox/Archive",
    "wiki_roots": ["1. Wiki", "2. Projects"],
    "raw_roots": ["Raw"],
    "index_output": "_system/reports/wiki-index.md",
    "lint_report_dir": "_system/reports/lint",
    "source_note_types": ["source"],
    "required_fields": ["type", "date"],
    "orphan_exempt_types": ["moc", "index"],
    "recent_days": 30,
    "inbox_stale_days": 7,
    "index_summary_chars": 120,
    "severity": {
        "source-missing": "P0",
        "review-after-expired": "P1",
        "broken-link": "P2",
        "orphan": "P2",
        "frontmatter-missing": "P2",
        "inbox-stale": "P2",
        "bad-filename": "P2",
    },
}

FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
KEY_RE = re.compile(r"^([A-Za-z_][\w\-]*)[ \t]*:[ \t]*(.*)$")
LIST_ITEM_RE = re.compile(r"^[ \t]*-[ \t]+(.*)$")


def setup_stdout() -> None:
    """Force UTF-8 output.

    On Windows a piped stdout defaults to the legacy code page (cp949 on
    Korean systems), which cannot encode every character in note names and
    would raise UnicodeEncodeError.
    """

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass


def nfc(value: str) -> str:
    """Normalize to NFC. macOS stores Korean file names decomposed (NFD)."""

    return unicodedata.normalize("NFC", value)


def key(value: str) -> str:
    """Comparison key for paths and link targets."""

    return nfc(value).casefold()


def read_text(path: Path) -> str:
    """Read a note as UTF-8, dropping a leading BOM (common on Windows)."""

    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def atomic_write(path: Path, content: str) -> None:
    """Write via a temporary file so a crash never leaves a half-written file."""

    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".md")
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        temporary.replace(path)
    except BaseException:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


class WikiConfig:
    """Folder roles and lint settings read from ``wiki-config.json``."""

    def __init__(self, vault: Path, data: Dict[str, Any], source: Optional[Path]) -> None:
        merged = dict(DEFAULTS)
        merged.update({k: v for k, v in data.items() if k != "severity"})
        severity = dict(DEFAULTS["severity"])
        severity.update(data.get("severity") or {})
        merged["severity"] = severity
        self.vault = vault
        self.source = source
        self.data = merged

    def __getattr__(self, name: str) -> Any:
        try:
            return self.__dict__["data"][name]
        except KeyError:
            raise AttributeError(name) from None

    def path(self, relative: str) -> Path:
        return self.vault / relative

    def severity_of(self, rule: str) -> str:
        return str(self.data["severity"].get(rule, "P2")).upper()


def load_config(vault: Optional[Path] = None, config: Optional[Path] = None) -> WikiConfig:
    """Load the config. Defaults: this script's vault and its system folder."""

    vault_path = (vault or DEFAULT_VAULT).resolve()
    if config is not None:
        config_path: Optional[Path] = config.resolve()
    elif vault is None:
        config_path = SYSTEM_DIR / CONFIG_NAME
    else:
        config_path = vault_path / SYSTEM_DIR.name / CONFIG_NAME
    data: Dict[str, Any] = {}
    if config_path is not None and config_path.is_file():
        try:
            data = json.loads(read_text(config_path))
        except json.JSONDecodeError as error:
            raise SystemExit(f"wiki-config.json 형식 오류: {config_path}: {error}")
        if not isinstance(data, dict):
            raise SystemExit(f"wiki-config.json 최상위는 객체여야 합니다: {config_path}")
        absent = [name for name in ("inbox", "inbox_archive", "wiki_roots", "raw_roots") if name not in data]
        if absent:
            print(f"경고: wiki-config.json에 {', '.join(absent)} 항목이 없어 기본값을 씁니다.", file=sys.stderr)
    else:
        print(f"경고: 설정 파일이 없어 기본값을 씁니다: {config_path}", file=sys.stderr)
        config_path = None
    return WikiConfig(vault_path, data, config_path)


def add_common_arguments(parser: Any) -> None:
    parser.add_argument("--vault", type=Path, default=None, help="Vault 루트 (기본: 이 스크립트가 든 vault)")
    parser.add_argument("--config", type=Path, default=None, help="wiki-config.json 경로 (기본: 시스템 폴더 안)")


def is_hidden(parts: Tuple[str, ...]) -> bool:
    return any(part.startswith(".") for part in parts)


def iter_files(root: Path) -> Iterator[Path]:
    """Yield every file under ``root`` in stable order, skipping dot folders."""

    if not root.is_dir():
        return
    for current, directories, files in os.walk(str(root)):
        directories[:] = sorted(
            (name for name in directories if not name.startswith(".") and name != "node_modules"),
            key=key,
        )
        for name in sorted(files, key=key):
            if not name.startswith("."):
                yield Path(current) / name


def relative_posix(path: Path, vault: Path) -> str:
    """Vault-relative path with forward slashes, NFC-normalized."""

    return nfc(path.relative_to(vault).as_posix())


def is_under(relative: str, folder: str) -> bool:
    """True when ``relative`` (posix) lies inside ``folder`` (posix)."""

    folder_key = key(folder).strip("/")
    relative_key = key(relative)
    return bool(folder_key) and (relative_key == folder_key or relative_key.startswith(folder_key + "/"))


def iter_notes(config: WikiConfig, roots: List[str], skip: Optional[List[str]] = None) -> Iterator[Tuple[Path, str]]:
    """Yield (absolute path, vault-relative posix path) for Markdown notes."""

    seen = set()
    for root in roots:
        for path in iter_files(config.path(root)):
            if path.suffix.lower() != ".md":
                continue
            relative = relative_posix(path, config.vault)
            if relative in seen or any(is_under(relative, folder) for folder in (skip or [])):
                continue
            seen.add(relative)
            yield path, relative


def _clean_scalar(raw: str) -> str:
    value = raw.strip()
    if value[:1] in ("'", '"'):
        # Quoted value: keep what is inside the quotes, drop anything after
        # the closing quote (such as a trailing "# comment").
        closing = value.find(value[0], 1)
        if closing != -1:
            return value[1:closing]
    # Unquoted value: a comment is not part of the value. "key:   # note" is empty.
    if value.startswith("#"):
        return ""
    return value.split(" #", 1)[0].strip()


def _parse_inline_list(raw: str) -> List[str]:
    inner = raw.strip()[1:-1]
    return [_clean_scalar(item) for item in inner.split(",") if item.strip()]


def split_frontmatter(text: str) -> Tuple[Optional[str], str]:
    """Return (frontmatter block or None, body)."""

    match = FRONTMATTER_RE.match(text)
    if not match:
        return None, text
    return match.group(1), text[match.end():]


def parse_frontmatter(text: str) -> Optional[Dict[str, Any]]:
    """Parse the subset of YAML that notes use: scalars and simple lists.

    Returns None when the note has no frontmatter block. Nested mappings and
    multi-line strings are ignored; no external YAML package is required.
    """

    block, _ = split_frontmatter(text)
    if block is None:
        return None
    fields: Dict[str, Any] = {}
    current: Optional[str] = None
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = LIST_ITEM_RE.match(line)
        if item and current is not None and line[:1] in (" ", "\t", "-"):
            if not isinstance(fields.get(current), list):
                fields[current] = []
            fields[current].append(_clean_scalar(item.group(1)))
            continue
        match = KEY_RE.match(line)
        if not match:
            continue
        current = match.group(1)
        raw = match.group(2).strip()
        if raw.startswith("[") and raw.endswith("]"):
            fields[current] = _parse_inline_list(raw)
        else:
            fields[current] = _clean_scalar(raw)
    return fields


def as_list(value: Any) -> List[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def parse_date(value: Any) -> Optional[date]:
    """Parse YYYY-MM-DD (with optional time). Returns None for 'none' or junk."""

    if value is None:
        return None
    text = str(value).strip()
    if not text or text.casefold() in {"none", "null", "~"}:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def modified_time(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime)
