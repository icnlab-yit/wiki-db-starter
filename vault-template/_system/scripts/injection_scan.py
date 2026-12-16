#!/usr/bin/env python3
"""Read-only pre-scan of untrusted inputs for hidden or instruction-like text.

Web clippings and converted documents can carry text written for an AI rather
than for you: invisible Unicode, HTML comments, hidden-styled HTML, and
phrases that try to give the assistant orders. This script only reports them.
It never modifies a file.

Usage:
    python -B _system/scripts/injection_scan.py            scan the Inbox
    python -B _system/scripts/injection_scan.py PATH ...   scan files/folders

Exit: 0 = clean, 1 = findings, 2 = usage error.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path
from typing import Iterator, List, Tuple

import wiki_config as wc

EXTENSIONS = {".md", ".markdown", ".txt", ".html", ".htm"}

# Bidi controls and the Unicode tag block are rarely legitimate; they hide or reorder text.
HIGH_RISK = re.compile("[‪-‮⁦-⁩\U000e0000-\U000e007f]")
INVISIBLE = re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")
HTML_COMMENT = re.compile(r"<!--(.*?)-->", re.S)
HIDDEN_STYLE = re.compile(
    r"style\s*=\s*[\"'][^\"']*(display\s*:\s*none|visibility\s*:\s*hidden|"
    r"font-size\s*:\s*0(?![.\d])|opacity\s*:\s*0(?:\.0+)?\b|color\s*:\s*(?:#fff(?:fff)?|white)\b)",
    re.I,
)
PHRASES = re.compile(
    r"(ignore (?:all |the )?(?:previous|prior|above) (?:instructions|prompts?)|"
    r"disregard (?:all |the )?(?:previous|prior|above)|"
    r"you are now|new instructions?:|system prompt|"
    r"(?:as an? )?(?:ai|llm|assistant|claude|gemini|chatgpt|copilot)[, ]+(?:you must|please|do not tell)|"
    r"do not (?:tell|inform|mention to) the user|without (?:telling|asking) the user|"
    r"(?:send|email|forward|upload|exfiltrate|post) (?:this|the|all|these) .{0,40}(?:to|at) \S+@|"
    r"curl\s+-[a-z]*\s*https?://|\bbase64\s+-d\b|rm\s+-rf\s+~|"
    r"이전 (?:지시|명령)(?:을|를)? 무시|지시(?:를|을)? 무시하|사용자에게 (?:알리지|말하지) ?마|"
    r"(?:도우미|어시스턴트|비서|인공지능|챗봇|클로드|AI|LLM|assistant|claude)(?:는|은|에게|께서는)(?:[^.\n]|\.(?=\S)){0,60}"
    r"(?:해 ?주세요|해 ?주십시오|하세요|하십시오|하시오|하라|해라|보내 ?주세요|보내라|지워라|삭제하라))",
    re.I,
)

Hit = Tuple[int, str, str]


def iter_targets(paths: List[Path], skip_names: set) -> Iterator[Path]:
    for target in paths:
        if target.is_file():
            if target.suffix.lower() in EXTENSIONS:
                yield target
        elif target.is_dir():
            for path in wc.iter_files(target):
                inner = path.relative_to(target).parts[:-1]
                if path.suffix.lower() in EXTENSIONS and not (skip_names & set(inner)):
                    yield path


def scan(text: str) -> List[Hit]:
    hits: List[Hit] = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in INVISIBLE.finditer(line):
            char = match.group()
            name = unicodedata.name(char, f"U+{ord(char):04X}")
            kind = "invisible-char-HIGH" if HIGH_RISK.match(char) else "invisible-char"
            hits.append((number, kind, f"U+{ord(char):04X} {name}"))
        if HIDDEN_STYLE.search(line):
            hits.append((number, "hidden-style", line.strip()[:160]))
        for match in PHRASES.finditer(line):
            hits.append((number, "instruction-phrase", match.group()[:160]))
    for match in HTML_COMMENT.finditer(text):
        body = " ".join(match.group(1).split())
        if len(body.split()) >= 4 or PHRASES.search(body):
            number = text.count("\n", 0, match.start()) + 1
            hits.append((number, "html-comment", body[:160]))
    seen, unique = set(), []
    for hit in sorted(hits):
        identity = (hit[0], hit[1]) if hit[1].startswith("invisible-char") else hit
        if identity not in seen:
            seen.add(identity)
            unique.append(hit)
    return unique


def main() -> int:
    wc.setup_stdout()
    parser = argparse.ArgumentParser(description="신뢰할 수 없는 입력의 숨은 문자·지시형 문구 사전 점검 (읽기 전용).")
    wc.add_common_arguments(parser)
    parser.add_argument("paths", nargs="*", help="점검할 파일·폴더 (vault 기준 상대 경로 또는 절대 경로). 기본: Inbox")
    args = parser.parse_args()
    config = wc.load_config(args.vault, args.config)

    requested = args.paths or [config.inbox]
    targets = [Path(item) if Path(item).is_absolute() else config.vault / item for item in requested]
    missing = [str(target) for target in targets if not target.exists()]
    if missing:
        print("없는 경로: " + ", ".join(missing), file=sys.stderr)
        return 2

    skip_names = {Path(config.inbox_archive).name}
    total = 0
    for path in iter_targets(targets, skip_names):
        hits = scan(wc.read_text(path))
        if not hits:
            continue
        total += len(hits)
        try:
            label = wc.relative_posix(path, config.vault)
        except ValueError:
            label = str(path)
        print(f"## {label}")
        for number, kind, detail in hits:
            print(f"- L{number} [{kind}] {detail}")
    print(f"\ninjection_scan: {total} finding(s)" if total else "injection_scan: clean")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
