---
description: Vault 구조 점검 — 깨진 링크, 고립 노트, 출처·frontmatter 누락, 오래된 Inbox 항목
---

# /lint — Vault 점검

노트가 쌓이면서 생기는 문제를 찾아 리포트를 만든다.

> 정본: `_system/rules/wiki-operations.md` §Lint, `_system/rules/frontmatter.md` §Lint가 검사하는 것. 먼저 읽는다.
> 스크립트 명령의 `python`은 `CLAUDE.md` "내 설정"의 Python 실행 명령으로 바꿔 쓴다.

## 절차

1. `python -B _system/scripts/build_index.py --check` — stale이면 `build_index.py`로 다시 생성한다.
2. `python -B _system/scripts/lint.py` — 리포트가 `_system/reports/lint/YYYY-MM-DD Lint Report.md`에 저장된다. exit 1은 P0·P1 항목이 있다는 뜻이다. 실행 실패가 아니다.
3. 리포트를 읽고 보고한다.
   - **P0·P1** — 항목마다 원인과 수정안을 제시한다. `review_after` 경과에는 연장안(+90일)을 함께 낸다.
   - **P2** — 건수와, 스크립트가 출력한 "직전 리포트 대비" 변화를 알린다. 눈에 띄는 것만 짚는다.
   - 고립 노트를 옮기거나 보관하자고 제안하려면 먼저 `python -B _system/scripts/lint.py --why "<노트>"`로 확인한다.
4. `log.md`에 `lint` 한 줄을 추가한다. 예: `## [2026-01-15 14:30] lint | 노트 42, P0 0, P1 1(review_after), P2 5. 깨진 링크 +2`

## 하지 않는 것

- 승인 없이 노트를 고치거나 옮기거나 지우지 않는다. 수정은 제안하고, 사용자가 번호로 승인한 것만 실행한다.
- P2를 자동으로 고치지 않는다. 아직 쓰지 않은 노트로 가는 링크는 일부러 만든 것일 수 있다.
- 리포트를 Inbox나 Wiki 폴더에 만들지 않는다.

Python을 쓸 수 없으면 그 사실을 알리고, 파일 검색으로 깨진 링크와 `source` 누락만 직접 확인해 보고한다.
