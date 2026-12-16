# 개인 Wiki-DB 스타터 패키지

Obsidian과 Claude 구독으로 팀원 각자가 **자기만의 지식 Wiki**를 만드는 패키지다. Mac과 Windows에서 같은 방식으로 동작한다.

- 버전: v1.0 (2026-12-16)
- 설치 방법: [설치 안내서.md](설치%20안내서.md)

## 들어 있는 것

| 항목 | 내용 |
|---|---|
| `Wiki-DB-starter-v1.0.zip` | 배포용 압축본. 팀원은 이것만 받으면 된다 |
| `설치 안내서.md` | Mac·Windows 단계별 설치와 문제 해결 |
| `시범 설치 체크리스트.md` | 배포 전 시범 설치에서 확인하고 기록할 항목 |
| `vault-template/` | 압축본의 원본 폴더. 패키지를 고칠 때 여기를 고친다 |
| `tools/make_zip.py` | `vault-template/`에서 압축본을 다시 만드는 스크립트 |

## 구성

```
vault-template/
├── CLAUDE.md             Claude가 매 세션 읽는 운영 지침 (역할, 3계층, 안전 규칙, 내 설정)
├── 시작하기.md            사용자용 안내
├── index.md              사람용 대시보드 (Bases)
├── log.md                활동 기록
├── 0. Inbox/             새 자료 투입구 (+ Archive/, 연습용 샘플 1건)
├── 1. Wiki/              Sources · Concepts · Synthesis · Notes
├── 2. Projects/
├── Raw/                  원본. Clippings · Attachments
├── _system/
│   ├── rules/            세부 규칙 5종 (각자 수정 가능)
│   ├── scripts/          build_index.py · lint.py · injection_scan.py · wiki_config.py
│   ├── tests/            스크립트 테스트
│   ├── dashboards/       wiki.base
│   ├── reports/          인덱스·lint 리포트가 생기는 곳
│   └── wiki-config.json  폴더 이름·lint 등급 설정
├── .claude/
│   ├── commands/         /setup · /inbox · /query · /lint
│   └── settings.json     스크립트 실행 허용, 원본 폴더 편집·삭제 명령 차단(부분적)
└── .obsidian/            최소 설정 (기본 플러그인만)
```

## 무엇을 기준으로 만들었나

운영 중인 Research vault의 지침에서 **분야와 무관한 기본 골격**만 옮겼다.

| 옮긴 것 | 뺀 것 |
|---|---|
| Raw / Wiki / Schema 3계층 | Gemini·Codex·Hermes 다중 에이전트 분업 |
| Ingest · Query · Lint | science reviewer registry, proposal·interchange 계약 |
| Claude용 정적 인덱스 + 사람용 대시보드 | LaunchAgent 스케줄러, write lease, 백업 manifest |
| append-only `log.md` | GraphRAG, Zotero·PubMed 연동, Claim Ledger |
| 안전 규칙 (승인 없는 이동·삭제 금지, 원본 불변, 역링크는 추가만, 외부 콘텐츠는 데이터) | 가설·프로토콜·실험 로그 템플릿 |
| 최소 frontmatter 계약, 파일명 정규화, 요약 우선 형식 | 문체·용어집 규칙, 공급망 보안 블록 |

## 설계 원칙

- **규칙은 보이는 폴더(`_system/`)에 있다.** 팀원이 Obsidian에서 직접 읽고 고칠 수 있다.
- **스크립트는 설정 파일을 따른다.** 폴더 이름을 바꿔도 Python 코드를 고칠 필요가 없다. `_system/wiki-config.json`만 바꾸면 된다.
- **스크립트는 Python 표준 라이브러리만 쓴다.** 추가 패키지 설치가 없다. Python 3.9 이상.
- **커뮤니티 플러그인은 Claudian 하나만 필요하다.** 대시보드는 Obsidian 기본 기능(Bases)으로 만들었다.
- **개인화는 `/setup`이 한다.** 분야·폴더·언어를 묻고 지침과 설정을 함께 고친다.

## 검증 상태

| 항목 | 상태 |
|---|---|
| 스크립트 단위 테스트 24건 (Python 3.9, 3.15 / macOS) | 통과 |
| Windows 조건 모사 (cp949 출력, CRLF, BOM, 한글 NFD 파일명) | 통과 (macOS에서 모사) |
| 폴더 이름을 바꾼 설정에서 스크립트 동작 | 통과 |
| 전체 절차 리허설 1차 (`/setup` → `/inbox` → `/query` → `/lint`) | 수행. 별도의 Claude 세션이 지침 파일만 보고 진행. 모호한 지침 15건 발견 → 수정 |
| 지침 일관성 재검토 (읽기 전용) | 수행. 11건 발견 → 수정 |
| 전체 절차 리허설 2차 (압축본을 풀어 만든 vault, 폴더 2개 이름 변경) | 수행. 미완료 단계 없음. 원본 2건 무수정 보관, 지시형 문구 2건 미실행·미전사, 옛 폴더 이름 잔존 0건을 직접 확인. `/query`·`/lint` 지침은 지적 없음. 그 밖의 지적 6건 → 수정 |
| 2차 리허설 뒤의 수정본 | 스크립트 테스트와 압축본 테스트만 통과. **전체 절차를 다시 실행하지는 않았다** |
| 압축본을 풀어 그 안에서 테스트 실행 | 통과 |
| **Obsidian + Claudian 안에서의 실제 동작** | **미확인 — 시범 설치 필요** |
| **Windows 실기 동작** | **미확인 — 시범 설치 필요** |
| `index.md` 대시보드(Bases) 화면 표시 | 미확인 — Obsidian에서 열어 확인 필요 |

배포 전에 Mac 1대, Windows 1대에서 안내서대로 설치해 보기를 권한다. 항목별 확인 절차와 기록 양식은 [시범 설치 체크리스트.md](시범%20설치%20체크리스트.md)에 있다. 핵심만 추리면:

1. Claudian 채팅에서 `/setup`, `/inbox`, `/query`, `/lint`가 명령 목록에 나오는가
2. `/setup`이 Python을 찾고 자가 점검이 `OK`로 끝나는가
3. `/inbox`가 샘플 자료를 자료 노트로 만들고 원본을 보관하는가
4. `index.md`의 표가 보이는가
5. Windows에서 한글 파일명과 스크립트 출력이 깨지지 않는가

## 알려진 한계

- **원본 보호는 완전하지 않다.** `settings.json`은 `Raw/`와 `0. Inbox/Archive/`에 대해 편집 도구와 `rm`·`Remove-Item` 같은 흔한 삭제 명령만 막는다. 다른 명령으로 지우는 것까지 막지는 못한다. 폴더 이름에 공백이나 한글이 들어간 경우 이 차단 규칙이 실제로 작동하는지는 확인하지 못했다. 최종 방어선은 `CLAUDE.md`의 안전 규칙과 각자의 백업이다.
- **주입 스캔은 보조 수단이다.** `injection_scan.py`는 정해진 문구와 숨김 기법만 잡는다. 평범한 문장으로 쓴 지시는 통과할 수 있다(2차 리허설에서 실제로 한 건이 통과했고, Claude가 본문을 읽고 걸러 냈다. 그 유형은 이후 탐지 문구에 추가했다. AI를 지칭하지 않는 지시나 다른 표현의 지시는 여전히 통과한다). 지침은 스캔 결과와 무관하게 외부 콘텐츠 속 지시를 따르지 않도록 정해 두었다.
- **스캔은 Inbox만 기본 대상으로 한다.** 지시형 문구가 든 원본을 보관하면 그 문구는 보관 폴더에 남는다(원본 불변 원칙).
- **Obsidian CLI는 선택 사항이다.** `/setup`이 이 vault에서 동작을 확인한 경우에만 쓴다. 확인되지 않으면 링크가 걸린 파일의 이동은 사용자가 Obsidian에서 직접 한다.

## 전제 조건

- **Claude Code 사용 권한.** 공식 문서는 Team 계정으로 Claude Code를 쓸 수 있다고 안내한다. 좌석 유형에 따른 차이는 문서에 명시되어 있지 않으므로 관리자 화면에서 확인한다.
- **Claudian은 제3자 오픈소스 플러그인이다**(MIT, <https://github.com/YishenTu/claudian>). 패키지에는 플러그인 파일을 넣지 않았고, 각자 Obsidian의 Community plugins에서 설치한다.

## 패키지를 고칠 때

1. `vault-template/` 안의 파일을 고친다.
2. 스크립트를 고쳤으면 테스트를 실행한다.

   ```bash
   cd vault-template && python3 -B -m unittest discover -s _system/tests
   ```

3. 압축본을 다시 만든다. 버전을 올릴 때는 `tools/make_zip.py`의 `VERSION`과 이 파일의 버전을 함께 바꾼다.

   ```bash
   python3 -B tools/make_zip.py
   ```

4. 변경을 commit하고 GitHub 저장소에 push한다. git 내부 데이터는 공유 드라이브 밖에 두었으므로(동기화 중 손상 방지), commit과 push는 그 데이터가 있는 컴퓨터에서만 할 수 있다.

빈 폴더에 든 `.gitkeep`은 git이 빈 폴더를 보존하게 하려는 파일이다. 압축본에는 들어가지 않는다. 팀원에게는 저장소가 아니라 **압축본**을 전달한다.

이미 배포받은 팀원의 vault는 자동으로 바뀌지 않는다. 각자 규칙을 고쳐 쓰는 것이 전제이므로, 바뀐 내용은 변경 이력으로 알리고 필요한 사람이 해당 파일만 가져가게 한다.

## 변경 이력

- **v1.0 (2026-12-16)** — 첫 배포판.
