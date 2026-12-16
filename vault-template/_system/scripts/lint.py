#!/usr/bin/env python3
"""Structural health check for the wiki. Read-only except for the report file.

Rules (severity is configurable in wiki-config.json):
    source-missing        a source note without a ``source`` field
    review-after-expired  ``review_after`` date has passed
    broken-link           [[wikilink]] that resolves to no file in the vault
    orphan                wiki note with no inbound link from another wiki note
    frontmatter-missing   no frontmatter, or a required field is missing
    inbox-stale           Inbox item untouched for longer than the limit
    bad-filename          placeholder / download-slug / Windows-unsafe file name

Usage:
    python -B _system/scripts/lint.py            write the report, print a summary
                                                 and the change since the last report
    python -B _system/scripts/lint.py --check    print only, write nothing
    python -B _system/scripts/lint.py --json     machine-readable findings
    python -B _system/scripts/lint.py --why "1. Wiki/Concepts/Note"

Exit: 0 = no P0/P1 findings, 1 = P0/P1 present, 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import wiki_config as wc

WIKILINK_RE = re.compile(r"!?\[\[([^\[\]\r\n]+?)\]\]")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
FENCE_RE = re.compile(r"^[ \t]*(```|~~~)")
PLACEHOLDER_NAME_RE = re.compile(r"^(untitled|new note|무제|제목 ?없음|새 ?노트)([ _-]?\d+)?$", re.I)
SLUG_NAME_RE = re.compile(r"^(s\d{5}-\d{3}-\d{5}-\w+|1-s2\.0-.+|\d{4}\.\d{4,5}(v\d+)?|pii[-_ ]?s\w+)$", re.I)
WINDOWS_UNSAFE_RE = re.compile(r'[<>:"|?*\\]')
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}

RULE_TITLES = {
    "source-missing": "자료 노트에 `source` 없음",
    "review-after-expired": "`review_after` 경과",
    "broken-link": "깨진 링크",
    "orphan": "고립 노트 (다른 wiki 노트에서 오는 링크 없음)",
    "frontmatter-missing": "frontmatter 누락",
    "inbox-stale": "Inbox에 오래 머문 항목",
    "bad-filename": "정리가 필요한 파일명",
}
RULE_ORDER = list(RULE_TITLES)


class Finding:
    def __init__(self, rule: str, severity: str, note: str, detail: str) -> None:
        self.rule = rule
        self.severity = severity
        self.note = note
        self.detail = detail

    def as_dict(self) -> Dict[str, str]:
        return {"rule": self.rule, "severity": self.severity, "note": self.note, "detail": self.detail}


def visible_lines(text: str) -> List[str]:
    """Lines with fenced code blocks and inline code blanked out."""

    lines: List[str] = []
    fence: Optional[str] = None
    for line in text.splitlines():
        marker = FENCE_RE.match(line)
        if marker:
            if fence is None:
                fence = marker.group(1)
            elif marker.group(1) == fence:
                fence = None
            lines.append("")
            continue
        lines.append("" if fence else INLINE_CODE_RE.sub(lambda m: " " * len(m.group()), line))
    return lines


def link_target(inner: str) -> str:
    """``Note#Heading|alias`` -> ``note`` comparison key ('' for same-note links)."""

    target = inner.replace("\\|", "|").split("|", 1)[0].split("#", 1)[0].strip()
    target = target.replace("\\", "/")
    while target.startswith("./"):
        target = target[2:]
    return wc.key(target.strip("/"))


def extract_links(text: str) -> List[Tuple[int, str, str]]:
    """Return (line number, raw inner text, target key) for each wikilink."""

    found = []
    for number, line in enumerate(visible_lines(text), 1):
        for match in WIKILINK_RE.finditer(line):
            target = link_target(match.group(1))
            if target:
                found.append((number, match.group(1), target))
    return found


class VaultMap:
    """Resolves wikilinks the way Obsidian does: by name or by path suffix."""

    def __init__(self, config: wc.WikiConfig) -> None:
        self.targets: Dict[str, Set[str]] = {}
        for path in wc.iter_files(config.vault):
            relative = wc.relative_posix(path, config.vault)
            parts = relative.split("/")
            for start in range(len(parts)):
                suffix = "/".join(parts[start:])
                self._add(suffix, relative)
                if suffix.lower().endswith(".md"):
                    self._add(suffix[:-3], relative)

    def _add(self, name: str, relative: str) -> None:
        self.targets.setdefault(wc.key(name), set()).add(relative)

    def resolve(self, target: str) -> Set[str]:
        return self.targets.get(target, set())


def scan(config: wc.WikiConfig, today: Optional[date] = None) -> Tuple[List[Finding], Dict[str, Any]]:
    today = today or date.today()
    findings: List[Finding] = []

    def add(rule: str, note: str, detail: str) -> None:
        findings.append(Finding(rule, config.severity_of(rule), note, detail))

    vault_map = VaultMap(config)
    notes = list(wc.iter_notes(config, list(config.wiki_roots)))
    note_set = {relative for _, relative in notes}
    inbound: Dict[str, Set[str]] = {relative: set() for relative in note_set}
    types: Dict[str, str] = {}
    source_types = {str(item).casefold() for item in config.source_note_types}
    exempt_types = {str(item).casefold() for item in config.orphan_exempt_types}
    link_count = 0

    for path, relative in notes:
        text = wc.read_text(path)
        fields = wc.parse_frontmatter(text)
        note_type = str((fields or {}).get("type") or "").strip().casefold()
        types[relative] = note_type

        if fields is None:
            add("frontmatter-missing", relative, "frontmatter 블록 없음")
        else:
            missing = [name for name in config.required_fields if not wc.as_list(fields.get(name))]
            if missing:
                add("frontmatter-missing", relative, "누락 필드: " + ", ".join(missing))
            if note_type in source_types and not wc.as_list(fields.get("source")):
                add("source-missing", relative, f"type: {note_type} 노트는 `source`가 필요")
            review = wc.parse_date(fields.get("review_after"))
            if review and review < today:
                add("review-after-expired", relative, f"review_after: {review.isoformat()} (연장 제안: {(today + timedelta(days=90)).isoformat()})")

        for number, raw, target in extract_links(text):
            link_count += 1
            resolved = vault_map.resolve(target)
            if not resolved:
                add("broken-link", relative, f"L{number} `{raw}`")
                continue
            for destination in resolved:
                if destination in inbound and destination != relative:
                    inbound[destination].add(relative)

        stem = Path(relative).stem
        if PLACEHOLDER_NAME_RE.match(stem):
            add("bad-filename", relative, "임시 이름")
        elif SLUG_NAME_RE.match(stem):
            add("bad-filename", relative, "다운로드 기본명·DOI slug")

    for path in wc.iter_files(config.vault):
        relative = wc.relative_posix(path, config.vault)
        for part in relative.split("/"):
            if WINDOWS_UNSAFE_RE.search(part) or part != part.rstrip(" .") or part.split(".")[0].casefold() in WINDOWS_RESERVED:
                add("bad-filename", relative, f"Windows에서 쓸 수 없는 이름: `{part}`")
                break

    for relative in sorted(note_set, key=wc.key):
        if not inbound[relative] and types.get(relative, "") not in exempt_types:
            add("orphan", relative, "inbound 0")

    limit = datetime.combine(today, datetime.min.time()) - timedelta(days=int(config.inbox_stale_days))
    for path in wc.iter_files(config.path(config.inbox)):
        relative = wc.relative_posix(path, config.vault)
        if wc.is_under(relative, config.inbox_archive):
            continue
        modified = wc.modified_time(path)
        if modified < limit:
            add("inbox-stale", relative, f"마지막 수정 {modified.strftime('%Y-%m-%d')}")

    stats = {
        "notes": len(notes),
        "links": link_count,
        "date": today.isoformat(),
        "inbound": inbound,
    }
    return findings, stats


def count_by_severity(findings: List[Finding]) -> Dict[str, int]:
    counts = {"P0": 0, "P1": 0, "P2": 0}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts


def count_by_rule(findings: List[Finding]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for finding in findings:
        counts[finding.rule] = counts.get(finding.rule, 0) + 1
    return counts


def previous_report(config: wc.WikiConfig) -> Optional[Tuple[str, Dict[str, int]]]:
    """Per-rule counts of the latest saved report, read before it is overwritten."""

    folder = config.path(config.lint_report_dir)
    reports = sorted((path for path in wc.iter_files(folder) if path.name.endswith("Lint Report.md")), key=lambda path: path.name)
    for path in reversed(reports):
        fields = wc.parse_frontmatter(wc.read_text(path)) or {}
        if fields.get("type") != "lint_report":
            continue
        counts = {}
        for name, value in fields.items():
            if name.startswith("count_") and str(value).isdigit():
                counts[name[len("count_"):]] = int(value)
        return str(fields.get("date") or path.name[:10]), counts
    return None


def describe_change(findings: List[Finding], previous: Optional[Tuple[str, Dict[str, int]]]) -> str:
    if previous is None:
        return "직전 리포트 없음"
    when, before = previous
    now = count_by_rule(findings)
    changes = []
    for rule in RULE_ORDER + sorted((set(now) | set(before)) - set(RULE_ORDER)):
        delta = now.get(rule, 0) - before.get(rule, 0)
        if delta:
            changes.append(f"{rule} {delta:+d}")
    return f"직전 리포트({when}) 대비: " + (", ".join(changes) if changes else "변화 없음")


def render_report(config: wc.WikiConfig, findings: List[Finding], stats: Dict[str, Any], change: str = "") -> str:
    counts = count_by_severity(findings)
    by_rule = count_by_rule(findings)
    rule_fields = "\n".join(f"count_{rule}: {by_rule.get(rule, 0)}" for rule in RULE_ORDER)
    rows = []
    sections = []
    for rule in RULE_ORDER + sorted({f.rule for f in findings} - set(RULE_ORDER)):
        items = [f for f in findings if f.rule == rule]
        rows.append(f"| {config.severity_of(rule)} | `{rule}` | {RULE_TITLES.get(rule, rule)} | {len(items)} |")
        if not items:
            continue
        lines = []
        for item in items:
            name = f"[[{item.note[:-3]}]]" if item.note.lower().endswith(".md") else f"`{item.note}`"
            lines.append(f"- {name} — {item.detail}")
        sections.append(f"## {config.severity_of(rule)} · {RULE_TITLES.get(rule, rule)} ({len(items)})\n\n" + "\n".join(lines))

    body = "\n\n".join(sections) if sections else "발견된 항목이 없습니다."
    return f"""---
type: lint_report
date: {stats['date']}
{rule_fields}
---

# Lint Report {stats['date']}

{change}

| 항목 | 값 |
|---|---|
| 검사한 wiki 노트 | {stats['notes']} |
| 검사한 링크 | {stats['links']} |
| P0 | {counts.get('P0', 0)} |
| P1 | {counts.get('P1', 0)} |
| P2 | {counts.get('P2', 0)} |

| 등급 | 규칙 | 내용 | 건수 |
|---|---|---|---|
{chr(10).join(rows)}

> P0·P1은 확인이 필요한 항목이다. P2는 검토 대기열이며 자동으로 고치지 않는다.
> 고립 노트를 옮기거나 지우자고 제안하기 전에 `lint.py --why "<노트>"`로 근거를 확인한다.

{body}
"""


def explain(config: wc.WikiConfig, name: str) -> int:
    findings, stats = scan(config)
    target = wc.key(name[:-3] if name.lower().endswith(".md") else name).strip("/")
    matches = sorted(VaultMap(config).resolve(target) & set(stats["inbound"]), key=wc.key)
    if not matches:
        print(f"wiki 범위에서 노트를 찾지 못했습니다: {name}")
        return 2
    for relative in matches:
        sources = sorted(stats["inbound"][relative], key=wc.key)
        print(f"## {relative}")
        print(f"inbound {len(sources)}건")
        for source in sources:
            print(f"- {source}")
        for finding in findings:
            if finding.note == relative:
                print(f"* [{finding.severity}] {finding.rule}: {finding.detail}")
    return 0


def main() -> int:
    wc.setup_stdout()
    parser = argparse.ArgumentParser(description="Wiki 구조 점검.")
    wc.add_common_arguments(parser)
    parser.add_argument("--check", action="store_true", help="리포트 파일을 쓰지 않고 요약만 출력")
    parser.add_argument("--json", action="store_true", help="발견 항목을 JSON으로 출력 (파일을 쓰지 않음)")
    parser.add_argument("--why", metavar="NOTE", help="한 노트의 inbound 링크와 발견 항목을 출력")
    args = parser.parse_args()
    config = wc.load_config(args.vault, args.config)

    if args.why:
        return explain(config, args.why)

    findings, stats = scan(config)
    counts = count_by_severity(findings)
    blocking = counts.get("P0", 0) + counts.get("P1", 0)

    if args.json:
        payload = {
            "date": stats["date"],
            "notes": stats["notes"],
            "links": stats["links"],
            "counts": counts,
            "findings": [finding.as_dict() for finding in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if blocking else 0

    for root in config.wiki_roots:
        if not config.path(root).is_dir():
            print(f"경고: 설정된 폴더가 없습니다: {root}")
    change = describe_change(findings, previous_report(config))
    print(f"lint {stats['date']}: notes {stats['notes']}, links {stats['links']}, P0 {counts.get('P0', 0)}, P1 {counts.get('P1', 0)}, P2 {counts.get('P2', 0)}")
    for rule in RULE_ORDER:
        total = sum(1 for finding in findings if finding.rule == rule)
        if total:
            print(f"- [{config.severity_of(rule)}] {rule}: {total}")
    if not args.check:
        report = config.path(config.lint_report_dir) / f"{stats['date']} Lint Report.md"
        wc.atomic_write(report, render_report(config, findings, stats, change))
        print(f"report: {wc.relative_posix(report, config.vault)}")
    print(change)
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
