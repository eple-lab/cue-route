# 아키텍처

## 1. 비즈니스 층
강의를 보는 사람이 정리에 쓰는 시간을 줄인다. 자동 정리가 틀릴 수 있는 곳은 사람이 정한다.

## 2. 애플리케이션 층
```mermaid
flowchart TB
    U["주소와 대본 붙여넣기"] --> P["읽기와 검사"]
    P --> M["말끝에서 자르기"]
    M --> C["분류: 범주, 확신도, 농담 여부, 이유"]
    CFG["설정 파일"] -.-> C
    CFG -.-> G
    C --> G{"넘기기 판단"}
    G -->|할 일·일정| T["체크리스트"]
    G -->|질의응답| Q["질문과 답"]
    G -->|개념·이론| N["개념 노트"]
    G -->|애매함| X{"한 번 더 읽기"}
    X -->|정해짐| G
    X -->|그래도 모름| R["검토 대기"]
    G -->|수업 외| O["기록만"]
    R -->|사람이 범주 선택| G
    T --> S["화면"]
    Q --> S
    N --> S
    R --> S
    O --> S
```

| 부분 | 맡은 일 | 모르는 것 |
| --- | --- | --- |
| 읽기·합치기 | 시각과 글을 조각으로 만든다 | 범주 |
| 라우터 | 범주와 확신도를 적는다 | 넘기는 기준 |
| 넘기기 | 처리, 검토 대기, 범위 밖을 정한다 | 어떤 라우터가 답했는지 |
| 처리기 | 범주 하나의 결과를 만든다 | 다른 범주의 지시문 |
| 화면 | 보여 주고 사람의 선택을 받는다 | 모델 이름과 키 |

분류와 넘기기를 나누는 이유: 라우터를 바꿔도 넘기는 기준은 그대로이고, 기준을 바꿔도 분류 지시문을 건드리지 않는다.

## 3. 데이터 층
| 이름 | 항목 |
| --- | --- |
| Cue | `t`(초), `text` |
| Course | `id`, `title` (여러 강의의 묶음. MVP는 하나로 고정) |
| Lecture | `id`, `course_id`, `order`, `title`, `video_id` |
| Segment | `id`, `lecture_id`, `start`, `text`, `lines` |
| Decision | `segment_id`, `route`, `confidence`, `joke`, `unclear`, `refused`, `reason`, `router`, `config_version` |
| Result | `segment_id`, `action`(HANDLE·REVIEW·OUT_OF_SCOPE), `output`, `evidence`(시각), `status` |

MVP는 `result/` 아래 파일로 충분하다. 폴더와 형식은 [D-0015](decisions/0015-run-logs.md). 여러 강의를 모아 찾아야 하면 SQLite를 쓴다.

설정 예시(항목은 구현하며 확정):
```toml
version = "1"
threshold = 0.5

[[routes]]              # 위에 있을수록 우선한다
name = "TASK"
label = "할 일·일정"
description = "듣는 사람이 해야 할 일, 날짜, 기한"
handler = "checklist"   # 코드에 등록된 이름만
tools = ["resolve_date"] # 코드에 등록된 이름만
```

## 4. 기술 층
| 자리 | 선택 | 근거 |
| --- | --- | --- |
| 언어 | Python 3.12, uv | PC에 설치돼 있다 |
| 흐름 | LangGraph | PoC-05 |
| 서버 | FastAPI | [D-0010](decisions/0010-screen-stack.md) |
| 화면 | React + TypeScript, YouTube IFrame Player API | [D-0010](decisions/0010-screen-stack.md), PoC-03 |
| 모델 | Claude CLI Sonnet, 환경변수로 교체 | [D-0008](decisions/0008-local-model.md) |
| 라우터 | 규칙 / Claude CLI / Decisions API | [D-0009](decisions/0009-router-candidates.md) |

개발 PC: Windows 11, i5-1035G7, 메모리 16GB, 내장 그래픽. ffmpeg, 도커, PostgreSQL은 없다.

## 5. 폴더 (예정)
```text
config/routes.toml      범주 설정
src/cue_route/          읽기, 라우터, 넘기기, 처리기, 서버
web/                    화면 (React)
data/                   직접 만든 데모 대본과 평가셋
scripts/evaluate.py     채점
scripts/report.py       기록을 HTML로
result/                 실제 대본, 실행·평가 기록 (커밋 안 함)
tests/                  모델을 부르지 않는 테스트
```

## 6. 지키는 원칙
1. 고른 범주의 지시문과 근거만 처리 모델에 보낸다.
2. 모델 호출은 한 곳(포트)에만 둔다. 나머지 코드는 어떤 모델인지 모른다.
3. 사람에게 넘기는 일은 문장이 아니라 그래프의 경로로 만든다.
4. 테스트는 가짜 모델로 돌린다. 실제 모델은 평가에서만 부른다.
