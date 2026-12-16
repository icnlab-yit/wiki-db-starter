# Frontmatter 규칙

> `CLAUDE.md`가 가리키는 모듈이다. 노트를 만들거나 frontmatter를 고치기 전에 읽는다.

## 목적

모든 노트가 **무엇인지(type), 언제 만들었는지(date), 어디서 왔는지(source)** 를 스스로 들고 다니게 한다. 그래야 인덱스·대시보드·lint가 동작하고, 나중에 출처를 추적할 수 있다.

## 필드

```yaml
---
type: source            # 필수. 아래 표에서 하나만
date: 2026-01-15        # 필수. 이 노트를 만든 날 (YYYY-MM-DD)
tags: [주제1, 주제2]     # 권장
source: "https://..."   # 자료 노트는 필수. 그 밖에는 선택
original: "Raw/Clippings/파일.md"  # 선택. 보관한 원본의 경로가 source에 없을 때
summary: 한 줄 요약      # 선택. 인덱스에 표시된다
status: active          # 선택. draft | active | archived
confidence: medium      # 선택. high | medium | low
review_after: none      # 선택. YYYY-MM-DD | none
---
```

### `type`

| 값 | 뜻 | 기본 위치 |
|---|---|---|
| `source` | 자료 하나를 요약·전사한 노트 (논문, 기사, 책, 영상, 회의, 문서) | `1. Wiki/Sources/` |
| `concept` | 반복해서 나오는 개념·인물·기관·방법을 모으는 허브 노트 | `1. Wiki/Concepts/` |
| `synthesis` | 여러 노트를 종합한 정리·비교·결론 | `1. Wiki/Synthesis/` |
| `project` | 진행 중인 일의 계획·기록 | `2. Projects/` |
| `note` | 위에 해당하지 않는 일반 메모·아이디어 | `1. Wiki/Notes/` (프로젝트에 속하면 그 프로젝트 폴더) |
| `moc` | 다른 노트로 가는 목차 노트 | `1. Wiki/Notes/` (특정 폴더의 목차면 그 폴더) |

새 노트는 정확히 하나를 고른다. 유형을 새로 만들고 싶으면 이 표에 행을 추가하고, 자료 성격의 유형이면 `_system/wiki-config.json`의 `source_note_types`에도 넣는다.

### 필드별 규칙

| 필드 | 규칙 |
|---|---|
| `date` | 노트를 만든 날(= vault에 넣은 날)이다. 자료의 발행일이 아니다. 발행일이 필요하면 `published:`를 따로 둔다. 미래 날짜를 쓰지 않는다 |
| `source` | 추적할 수 있는 출처 하나. URL, DOI, vault 안 원본 파일 경로 중 하나. 셋 다 없는 자료(회의, 대화)는 날짜와 이름으로 특정한다(예: `"2026-01-15 주간 회의"`). 따옴표로 감싼 문자열로 쓴다. 지어내지 않는다 |
| `original` | 원본 사본을 vault에 보관했고 그 경로가 `source`에 적혀 있지 않을 때 그 경로. 따옴표로 감싼 문자열 |
| `tags` | 3–5개. 주제를 나타내는 명사로 쓴다. 공백 대신 하이픈을 쓴다(`기억-공고화`). 새로 만들기 전에 인덱스에서 이미 쓰는 태그를 찾아 재사용한다 |
| `summary` | 한 문장. 노트의 결론이나 핵심 주장을 쓴다 |
| `confidence` | 이 노트의 내용을 얼마나 믿을 수 있는가. `high`는 원본과 대조해 확인한 내용, `medium`은 기본값, `low`는 추측이거나 출처 자체가 검증되지 않은 경우 |
| `review_after` | "이 날 이후 다시 확인할 것"이라는 표시다. 무효가 된다는 뜻이 아니다. 상대 표현("3개월 뒤")을 쓰지 않고 날짜로 쓴다. 재검토가 필요 없으면 `none` |

## Lint가 검사하는 것

| 등급 | 규칙 | 조건 |
|---|---|---|
| P0 | `source-missing` | `type: source` 노트에 `source`가 없거나 비어 있음 |
| P1 | `review-after-expired` | `review_after` 날짜가 지남 |
| P2 | `frontmatter-missing` | frontmatter가 없거나 `type`·`date`가 빠짐 |

필수 필드 목록은 `_system/wiki-config.json`의 `required_fields`에서 바꿀 수 있다.

## 적용 범위

- **새 노트**: 위 frontmatter를 넣는다.
- **기존 노트**: 한꺼번에 소급 수정하지 않는다. 그 노트를 고칠 일이 생겼을 때 함께 보강한다.
- **보강은 추가만 한다.** 이미 있는 키의 값을 덮어쓰지 않는다.
- **원본**(`Raw/`, `0. Inbox/Archive/`): 적용하지 않는다.
