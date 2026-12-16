# Wiki 운영 (Ingest · Query · Lint)

> `CLAUDE.md`가 가리키는 모듈이다. `/query`, `/lint`, 인덱스·log 갱신 전에 읽는다.
> 스크립트 명령의 `python`은 `CLAUDE.md` "내 설정"의 Python 실행 명령으로 바꿔 쓴다.

## 핵심 원칙

이 vault는 누적형 wiki다. 다만 Claude는 노트를 무차별로 다시 쓰지 않는다. 인덱스와 점검 스크립트로 후보를 좁히고, **제안 → 승인 → 실행 → 확인** 순서로 진행한다.

- **Ingest**: `_system/rules/inbox-triage.md`를 따른다.
- **Query**: 인덱스로 후보 노트를 찾고, 그 노트만 열어 답한다.
- **Lint**: 스크립트로 구조를 점검하고, 고칠 것은 제안한다.

## 인덱스

| 파일 | 대상 | 갱신 |
|---|---|---|
| `_system/reports/wiki-index.md` | Claude | `build_index.py`가 생성. 내용이 바뀌지 않았으면 다시 쓰지 않는다 |
| `index.md` | 사람 | 대시보드. 폴더·유형 구조가 바뀔 때만 고친다 |

- `build_index.py --check`는 읽기 전용이다. stale이면 exit 1을 낸다.
- 기본 실행은 stale일 때만 생성하고, 최신이면 아무것도 하지 않는다.
- 인덱스의 Catalog는 노트마다 `type`과 한 줄 요약을 보여 준다. 요약은 frontmatter `summary`가 있으면 그것을, 없으면 본문 첫 문장을 쓴다. 중요한 노트에는 `summary`를 적어 두면 검색 품질이 좋아진다.
- `0. Inbox/Archive/`는 인덱스에 넣지 않는다.

## Query

1. `build_index.py --check` → stale이면 다시 생성한다.
2. `_system/reports/wiki-index.md`를 읽고 질문과 관련된 노트 후보를 고른다. 부족하면 파일 내용 검색으로 보충한다.
3. 후보 노트를 실제로 열어 읽는다. 인덱스의 한 줄 요약만 보고 답하지 않는다.
4. 답변에는 근거 노트를 `[[노트]]` 링크로 단다. vault에 근거가 없는 부분은 "vault에 없음"이라고 구분해 말한다. 일반 지식으로 보충했다면 그렇게 표시한다.
5. 노트끼리 내용이 충돌하면 숨기지 않고 양쪽을 제시한다.
6. 답이 여러 노트를 종합한 것이고 다시 쓸 가치가 있으면, **종합 노트로 저장할지 제안한다.** 승인하면 `templates.md` §3으로 `Synthesis` 폴더에 만들고 `synthesis`로 log한다.
7. 단순 조회는 log하지 않는다. 노트를 만들거나 고쳤을 때만 log한다.

## Lint

1. `build_index.py --check` → stale이면 다시 생성한다.
2. `lint.py`를 실행한다. 리포트는 `_system/reports/lint/YYYY-MM-DD Lint Report.md`에 저장된다. Inbox에 리포트를 만들지 않는다. 같은 날 다시 실행하면 그날의 리포트를 덮어쓴다. 스크립트가 덮어쓰기 전에 직전 리포트와 비교해 "직전 리포트 대비" 줄을 출력한다.
3. 결과를 등급별로 보고한다.

| 등급 | 뜻 | 기본 규칙 |
|---|---|---|
| **P0** | 반드시 확인 | `source-missing` (자료 노트에 출처 없음) |
| **P1** | 확인 필요 | `review-after-expired` (재검토 날짜 경과) |
| **P2** | 검토 대기열 | `broken-link`, `orphan`, `frontmatter-missing`, `inbox-stale`, `bad-filename` |

- P0·P1이 있으면 스크립트가 exit 1을 낸다. 이는 실행 실패가 아니라 "확인할 항목 있음"이다.
- 등급은 `_system/wiki-config.json`의 `severity`에서 바꿀 수 있다.
- **P2는 자동으로 고치지 않는다.** 아직 쓰지 않은 노트로 가는 링크는 일부러 만든 것일 수 있다.
- `review-after-expired`는 연장안(+90일)을 함께 제시한다.
- 고립 노트를 옮기거나 보관하자고 제안하려면 먼저 `lint.py --why "<노트>"`로 들어오는 링크를 확인한다.
- 리포트 저장, 인덱스 재생성, log 추가는 lint의 정상 산출물이므로 바로 수행한다. 노트 수정·이동·삭제는 제안에 머문다.

4. `log.md`에 `lint` 한 줄을 추가한다. 단, `/inbox` 안에서 이어서 실행한 lint는 그 작업의 `ingest` 줄에 합치고 따로 적지 않는다.

## log.md

- 형식: `## [YYYY-MM-DD HH:MM] action | 요약`. 요약은 300자 이내.
- append-only다. 기존 줄을 고치거나 지우지 않는다.
- 한 작업에 한 줄만 쓴다. 작업 안의 인덱스 갱신·역링크를 따로 적지 않는다.
- 최근 활동 확인: `log.md`에서 `## [`로 시작하는 마지막 20줄을 본다.

## 링크 위생

- 본문의 wikilink를 백틱으로 감싸지 않는다. `` `[[노트]]` ``는 Obsidian에서 클릭되지 않고 그래프에도 잡히지 않는다.
- 연결은 본문 `## Related Notes` 절에 둔다. frontmatter `related:`에만 두면 본문 흐름에서 보이지 않는다.
- 링크마다 **연결 이유**를 한 구절로 적는다. 예: `- [[노트]] — 같은 방법을 다른 조건에서 적용`.
- 기존 노트의 링크 형식을 소급해서 고치지 않는다.
