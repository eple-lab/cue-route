# 병렬 개발

근거: [D-0020](decisions/0020-parallel-development.md). 상태: 1차 병렬 개발 끝 (2026-12-23).

## 1. 순서
```mermaid
flowchart TB
    W0["단계 0: 약속 정하기 (이 세션)"] --> A["가. 대본과 흐름 (Sonnet)"]
    W0 --> B["나. 라우터와 모델 연결 (Sonnet)"]
    W0 --> C["다. 범주별 처리와 도구 (Sonnet)"]
    W0 --> D["라. 화면 (Sonnet)"]
    W0 --> E["마. 기록과 채점 (Haiku)"]
    A --> W2["단계 2: 합치기와 실제 실행 (이 세션)"]
    B --> W2
    C --> W2
    D --> W2
    E --> W2
    W2 --> R["단계 3: 독립 검토 (Sonnet)"]
    R --> W4["단계 4: 조정과 holdout (이 세션)"]
```

## 2. 나누기
| 묶음 | 하는 일 | 주인인 파일 | 다 됐다의 기준 |
| --- | --- | --- | --- |
| 0 이 세션 | 데이터 모양, 함수 약속, 설정 파일, 의존성 설치, 화면 뼈대 | `pyproject.toml`, `config/`, `src/cue_route/models.py`, `ports.py` | 다섯 묶음이 서로 묻지 않고 시작할 수 있다 |
| 가 Sonnet | 대본 읽기, 말끝 자르기, 설정 검사, 그래프, 넘기기, 한 번 더 읽기 | `transcript.py`, `segment.py`, `config.py`, `graph.py`와 그 테스트 | 가짜 라우터로 모든 경로 통과 |
| 나 Sonnet | 규칙·Claude CLI·Decisions 라우터, Claude CLI·OpenAI·Gemini 연결, 매뉴얼로 지시문 만들기 | `routers/`, `llm/`와 그 테스트 | 가짜 응답 테스트 통과. 거절, 시간 초과, 형식 오류 포함 |
| 다 Sonnet | 체크리스트·질문과 답·노트 처리기, 읽기 도구 3개, 날짜 계산, 없는 숫자 찾기 | `handlers/`, `tools/`와 그 테스트 | 가짜 모델 테스트 통과. 도구 3번 제한 포함 |
| 라 Sonnet | 강의 화면. [시안](mockups/README.md)을 React로 | `web/` | 예시 기록만으로 모든 상태가 열린다 |
| 마 Haiku | JSONL 기록, HTML 보고서, 정확도·macro F1·혼동 행렬 | `runlog.py`, `report.py`, `metrics.py`와 그 테스트 | 손으로 계산한 작은 예와 같다 |
| 2 이 세션 | 서버, `--route-only`, 합치기, 실제 모델로 실행 | `server.py`, `cli.py` | 데모 대본이 끝까지 돈다 |
| 3 Sonnet | 만든 과정을 모르는 상태로 버그와 보안 검토 | 읽기만 | 재현되는 문제 목록 |

## 3. 부딪히지 않게
- 공통 파일은 이 세션만 고친다. 약속을 바꿔야 하면 멈추고 보고한다.
- 임시 파일은 묶음마다 자기 폴더에만 둔다.
- 실제 모델 호출은 합친 뒤 이 세션이 한다. 하위 에이전트는 가짜 응답으로 시험한다.
- `data/evalset/v1-holdout.jsonl`은 아무도 열지 않는다.

## 4. 쓰는 양 (추정)
오늘 하위 에이전트 하나가 6만~9만5천 토큰을 썼다(조사 2번, 평가셋 쓰기, 라벨 붙이기). 코드를 쓰는 일은 더 들 것으로 보아 하나에 10만~20만, **모두 합쳐 60만~120만 토큰**으로 짐작한다.

## 5. 해 보니 (계속 적는다)
### 좋았던 방법
| 날짜 | 방법 | 효과 |
| --- | --- | --- |
| 2026-12-23 | 평가셋을 쓰는 쪽과 라벨 붙이는 쪽을 나누고, 이 세션은 holdout을 열지 않음 | 라우터를 고치는 쪽이 정답을 모르는 상태를 지킴 |
| 2026-12-23 | 평가셋을 쓰는 동안 PoC-06, 07을 진행 | 기다리는 시간이 없었음 |
| 2026-12-23 | 데이터 모양(`models.py`)과 함수 이름을 먼저 정하고 커밋한 뒤 나눔 | 합친 첫 실행에서 데모 대본이 끝까지 돌았다. 모양이 안 맞은 곳이 없었음 |
| 2026-12-23 | 화면 묶음에 예시 기록(JSON)을 먼저 줌 | 서버가 없어도 화면을 끝까지 만들고 시험함 |
| 2026-12-23 | 하위 에이전트가 도는 동안 이 세션이 서버와 그 테스트를 씀 | 합치기까지 기다리는 시간이 거의 없었음 |
| 2026-12-23 | 만든 과정을 모르는 에이전트에게 "재현한 것만" 보고하게 함 | 테스트 392개가 통과한 뒤에도 실제 버그 9건을 찾음. 취향 지적이 섞이지 않음 |
| 2026-12-23 | 고칠 일을 새로 맡기지 않고 만든 에이전트에게 돌려보냄 | 맥락을 다시 설명하지 않아도 됨 |
| 2026-12-23 | "보고에 문장과 정답을 적지 말 것"처럼 하지 말 것을 구체적으로 적음 | 숨긴 문제가 보고에 새지 않음 |

### 고칠 방법
| 날짜 | 있었던 일 | 다음부터 |
| --- | --- | --- |
| 2026-12-23 | 평가셋을 쓴 모델과 라우터 모델이 같은 계열이라 만점이 나옴 | 평가셋은 라우터와 다른 계열의 모델이나 사람이 쓴다 |
| 2026-12-23 | 시안에 없던 "제목"을 화면 묶음이 고정 글로 채움 | 서버가 받는 칸과 시안의 칸을 시작 전에 맞춰 본다 |
| 2026-12-23 | 하위 에이전트가 공용 임시 폴더의 `check.py`를 같은 이름으로 덮어씀 | 묶음마다 폴더를 따로 준다 |
| 2026-12-23 | 두 라벨러가 같은 종류의 모델이라 48건이 모두 일치. 문제가 쉬운 것인지 함께 틀린 것인지 알 수 없음 | 확인은 다른 모델이나 사람이 한다 |

### 묶음별 기록
| 묶음 | 모델 | 걸린 시간 | 토큰 | 합칠 때 고친 것 |
| --- | --- | --- | --- | --- |
| 가. 대본과 흐름 | Sonnet | 4분 57초 | 12.2만 | 다시 읽기를 함께 돌리게 바꿈(첫 결과 20초 → 7초) |
| 나. 라우터와 모델 연결 | Sonnet | 3분 58초 | 14.3만 | 없음. 실제 호출도 한 번에 됨 |
| 다. 처리와 도구 | Sonnet | 4분 57초 | 12.0만 | 검토에서 날짜와 숫자 확인 문제가 나와 돌려보냄 |
| 라. 화면 | Sonnet | 6분 15초 | 17.0만 | 제목 칸, 노트 줄바꿈, 검토 탭에 머물기 |
| 마. 기록과 채점 | Haiku | 5분 4초 | 14.1만 | 없음 |
| 독립 검토 | Sonnet | 3분 40초 | 19.5만 | 재현된 문제 9건 |

- 다섯 묶음을 차례로 했다면 25분 11초, 함께 해서 **6분 15초**(가장 긴 묶음)가 걸렸다.
- 다섯 묶음은 69.6만 토큰, 검토까지 89.1만 토큰이다. 짐작(60만~120만) 안이다. 고치러 돌려보낸 세 묶음은 3분 1초, 4분 26초, 4분 29초가 더 걸렸고, 여섯 에이전트의 누적은 97.4만 토큰이 됐다.
- 시간과 토큰은 하위 에이전트가 끝날 때 앱이 알려 준 값이다.

## 6. 약속한 함수
데이터 모양은 `models.py`, 묶음 사이의 모양은 `ports.py`, 서버와 화면은 [서버와 화면의 약속](11-api.md)에 있다.

| 묶음 | 함수 | 하는 일 |
| --- | --- | --- |
| 가 | `transcript.parse_transcript(text) -> list[Cue]` | 두 가지 붙여넣기 모양을 읽는다. 잘못되면 `TranscriptError`(메시지는 화면에 보일 말) |
| 가 | `transcript.parse_video_id(url) -> str` | 유튜브 주소에서 11자 번호. 잘못되면 `VideoUrlError` |
| 가 | `segment.split_segments(cues) -> list[Segment]` | 말끝에서 자르기 |
| 가 | `config.load_config(path, handlers, tools) -> AppConfig` | 등록되지 않은 처리기·도구 이름이면 `ConfigError` |
| 가 | `graph.run_pipeline(segments, *, config, router, recheck, handlers, make_context, emit, route_only=False)` | 분류, 넘기기, 묶기, 정리. 사건을 `emit`으로 보낸다 |
| 가 | `graph.handle_group(group, *, config, handlers, make_context) -> Result` | 사람이 고른 묶음 하나를 정리 |
| 나 | `routers.make_router(name, *, config, manual, llm=None, use_manual=True) -> Router` | `rule` · `claude_cli` · `decisions` |
| 나 | `routers.make_rechecker(llm, *, config, manual) -> Rechecker` | 앞뒤를 보고 한 번 더 읽기 |
| 나 | `routers.manual.load_manual(path) -> Manual` | 매뉴얼의 판과 규칙. 지시문을 여기서 만든다 |
| 나 | `llm.make_llm(provider, model=None) -> LLMClient` | `claude_cli` · `openai` · `google` |
| 다 | `handlers.HANDLERS: dict[str, Handler]` | `checklist` · `qa_pairs` · `concept_note` |
| 다 | `tools.TOOLS: dict[str, Tool]` | `resolve_date` · `get_context` · `search_transcript` |
| 마 | `runlog.RunLog(path)`: `append(event)`, `read(after) -> (list, next)` | JSONL 쓰기와 읽기. 여러 스레드에서 안전 |
| 마 | `report.run_html(events) -> str`, `report.eval_html(rows, summary, previous=None) -> str` | 한 파일로 열리는 HTML |
| 마 | `metrics.classification(rows, labels)`, `metrics.handoff(rows)`, `metrics.threshold_table(rows, thresholds)` | 정확도, macro F1, 혼동 행렬, 넘긴 비율 |
