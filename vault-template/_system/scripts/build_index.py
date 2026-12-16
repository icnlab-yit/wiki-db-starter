#!/usr/bin/env python3
"""Build the static wiki index that Claude reads before a Query, Ingest or Lint.

The index is a cache, not a source of truth. Its fingerprint covers every note
in the wiki folders plus the active Inbox items, so unchanged input never
rewrites the file. ``--check`` is read-only and exits 1 when the index is stale.

Usage:
    python -B _system/scripts/build_index.py --check
    python -B _system/scripts/build_index.py
"""

from __future__ import annotations

import argparse
import hashlib
import re
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import wiki_config as wc

INDEX_FORMAT_VERSION = "1"
FINGERPRINT_RE = re.compile(r"(?m)^source_fingerprint:\s*([^\s#]+)\s*$")
SKIP_LINE_RE = re.compile(r"^(#{1,6}\s|>|\||```|~~~|---+\s*$|!\[\[|<)")
MARKUP_RE = re.compile(r"[*_`]|\[\[|\]\]")

Note = Tuple[Path, str]


def collect(config: wc.WikiConfig) -> Tuple[List[Note], List[Note]]:
    """Return (wiki notes, active inbox notes), each in stable path order."""

    wiki = list(wc.iter_notes(config, list(config.wiki_roots)))
    inbox = list(wc.iter_notes(config, [config.inbox], skip=[config.inbox_archive]))
    return wiki, inbox


def source_fingerprint(config: wc.WikiConfig, notes: List[Note]) -> str:
    digest = hashlib.sha256()
    settings = "|".join(
        [
            INDEX_FORMAT_VERSION,
            ",".join(config.wiki_roots),
            str(config.inbox),
            str(config.inbox_archive),
            str(config.recent_days),
            str(config.index_summary_chars),
        ]
    )
    digest.update(wc.nfc(settings).encode("utf-8"))
    digest.update(b"\0")
    for path, relative in notes:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        try:
            digest.update(path.read_bytes())
        except OSError:
            pass
        digest.update(b"\0")
    return digest.hexdigest()


def note_link(relative: str) -> str:
    return f"[[{relative[:-3]}]]"


def summarize(fields: Optional[Dict[str, Any]], body: str, limit: int) -> str:
    """One-line description: ``summary``/``description`` field, else first prose line."""

    for name in ("summary", "description"):
        value = (fields or {}).get(name)
        if isinstance(value, str) and value.strip():
            return _clip(value.strip(), limit)
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or SKIP_LINE_RE.match(stripped):
            continue
        return _clip(MARKUP_RE.sub("", stripped).lstrip("-+ ").strip(), limit)
    return ""


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: max(limit - 1, 1)].rstrip() + "…"


def build_content(config: wc.WikiConfig, wiki: List[Note], inbox: List[Note], fingerprint: str, now: datetime) -> str:
    cutoff = now - timedelta(days=int(config.recent_days))
    limit = int(config.index_summary_chars)
    counts = {root: 0 for root in config.wiki_roots}
    catalog: Dict[str, List[str]] = {}
    recent: List[Tuple[datetime, str]] = []

    for path, relative in wiki:
        text = wc.read_text(path)
        fields = wc.parse_frontmatter(text)
        _, body = wc.split_frontmatter(text)
        for root in config.wiki_roots:
            if wc.is_under(relative, root):
                counts[root] += 1
                break
        note_date = wc.parse_date((fields or {}).get("date"))
        note_time = datetime.combine(note_date, time.min) if note_date else wc.modified_time(path)
        if note_time >= cutoff:
            recent.append((note_time, f"- {note_link(relative)} — {note_time.strftime('%Y-%m-%d')}"))

        details = [str((fields or {}).get("type") or "").strip(), summarize(fields, body, limit)]
        suffix = " — ".join(part for part in details if part)
        folder = relative.rsplit("/", 1)[0] if "/" in relative else "."
        catalog.setdefault(folder, []).append(f"- {note_link(relative)}" + (f" — {suffix}" if suffix else ""))

    inbox_lines = sorted(
        ((wc.modified_time(path), f"- {note_link(relative)}") for path, relative in inbox),
        key=lambda item: (item[0], item[1]),
        reverse=True,
    )

    def lines_or_none(values: List[str]) -> str:
        return "\n".join(values) if values else "- 없음"

    scope = "\n".join(f"- `{root}` — {counts[root]} notes" for root in config.wiki_roots)
    recent_text = lines_or_none([line for _, line in sorted(recent, key=lambda item: (item[0], item[1]), reverse=True)])
    catalog_text = "\n\n".join(
        f"### {folder} ({len(entries)})\n" + "\n".join(entries) for folder, entries in sorted(catalog.items(), key=lambda item: wc.key(item[0]))
    ) or "- 없음"

    return f"""---
type: wiki_index
index_format_version: {INDEX_FORMAT_VERSION}
last_updated: {now.strftime('%Y-%m-%d %H:%M:%S')}
source_fingerprint: {fingerprint}
---

# Wiki Index (Claude용 정적 인덱스)

> `build_index.py`가 생성한다. 직접 고치지 않는다.
> Query·Ingest·Lint 전에 `build_index.py --check`를 실행하고 stale일 때만 다시 만든다.

## Scope
{scope}
- **Total** — {sum(counts.values())} notes
- `{config.inbox}`는 정리 대기열이며 위 범위에 포함하지 않는다.

## Recent (최근 {config.recent_days}일, `date` 기준·없으면 수정 시각)
{recent_text}

## Inbox Queue (Archive 제외, 최근 수정 순)
{lines_or_none([line for _, line in inbox_lines])}

## Catalog
{catalog_text}
"""


def existing_fingerprint(output: Path) -> Optional[str]:
    match = FINGERPRINT_RE.search(wc.read_text(output))
    return match.group(1) if match else None


def is_current(output: Path, fingerprint: str) -> bool:
    return output.is_file() and existing_fingerprint(output) == fingerprint


def build_index(config: wc.WikiConfig, now: Optional[datetime] = None) -> Tuple[bool, str]:
    """Write only when inputs changed. Return (changed, fingerprint)."""

    wiki, inbox = collect(config)
    fingerprint = source_fingerprint(config, wiki + inbox)
    output = config.path(config.index_output)
    if is_current(output, fingerprint):
        return False, fingerprint
    wc.atomic_write(output, build_content(config, wiki, inbox, fingerprint, now or datetime.now()))
    return True, fingerprint


def main() -> int:
    wc.setup_stdout()
    parser = argparse.ArgumentParser(description="Wiki 정적 인덱스를 만들거나 최신 여부를 확인한다.")
    wc.add_common_arguments(parser)
    parser.add_argument("--check", action="store_true", help="읽기 전용. 인덱스가 stale이면 exit 1.")
    args = parser.parse_args()
    config = wc.load_config(args.vault, args.config)
    output = config.path(config.index_output)

    missing = [root for root in list(config.wiki_roots) + [config.inbox] if not config.path(root).is_dir()]
    for root in missing:
        print(f"경고: 설정된 폴더가 없습니다: {root}")

    if args.check:
        wiki, inbox = collect(config)
        current = is_current(output, source_fingerprint(config, wiki + inbox))
        print(f"wiki index {'current' if current else 'stale'}: {wc.relative_posix(output, config.vault)}")
        return 0 if current else 1
    changed, _ = build_index(config)
    print(f"wiki index {'generated' if changed else 'unchanged'}: {wc.relative_posix(output, config.vault)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
