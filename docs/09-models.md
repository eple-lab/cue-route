# 모델과 실행 옵션

이름 확인: 2026-12-23. 모델 이름은 자주 바뀌므로 바꿀 때 공식 문서를 다시 본다.

## 1. 라우터 (`ROUTER`)
| 값 | 쓰는 것 | 키 | MVP |
| --- | --- | --- | --- |
| `decisions` | OpenAI `gpt-6-luna` (Decisions API가 받는 유일한 모델) | `OPENAI_API_KEY` | ● |
| `claude_cli` | `ROUTER_MODEL`. 비우면 `LLM_MODEL`과 같은 모델 | 없음 | ● |
| `rule` | 키워드 규칙. 모델을 부르지 않는다 | 없음 | ● |

## 2. 정리하는 모델 (`LLM_PROVIDER`, `LLM_MODEL`)
| 제공자 | 주로 쓰는 모델 | 싸고 빠른 모델 | 가격: 주 모델 입력 / 출력 (100만 토큰) | 상태 |
| --- | --- | --- | --- | --- |
| `claude_cli` | `claude-sonnet-5-6` | `claude-haiku-5-5` | 구독 사용량 | MVP. 호출 확인함 |
| `openai` | `gpt-6.2-sol` | `gpt-6-luna` | $2 / $10 | MVP. 키 있음, 정리 호출은 아직 안 해 봄 |
| `google` | `gemini-helium` | `gemini-3.5-flash-lite` | 문서에서 확인 못 함 | **MVP에 넣는다**(eple). 키가 없어 호출은 못 해 봄 |
| `anthropic` | `claude-sonnet-5-6` | `claude-haiku-5-5` | $2 / $10 | 자리만. 키가 생기면 |

- **Gemini는 뺀 것이 아니라 처음 문서에서 빠뜨렸다.** 뉴스레터 프로젝트의 연결 코드를 가져올 수 있게 같은 모양의 포트를 쓴다.
- 구글 문서는 새 프로젝트에 `gemini-helium` 또는 `gemini-3.5-flash-lite`를 권한다. 뉴스레터 프로젝트가 쓰는 `gemini-4-hydrogen`은 모델 표에 이름만 있고 설명이 없다.
- **CLI의 줄임말 주의:** `sonnet`은 이 PC의 CLI 2.1.341에서 `claude-sonnet-5-5`로 연결된다. `claude-sonnet-5-6`은 이름을 다 적으면 응답하고, CLI가 모르는 모델이라는 경고가 함께 나온다. 5.6은 공식 문서에 현재 모델로 올라 있고 설치된 CLI가 최신(2.1.357)보다 오래돼서 생긴 경고로 보인다(추측). 실행 기록에는 줄임말이 아니라 실제로 답한 모델 이름을 남긴다.
- 출처: https://platform.claude.com/docs/en/about-claude/models/overview , https://developers.openai.com/api/docs/models , https://aistudio.google.com/docs/models

## 3. 라우팅만 확인하기 (`--route-only`)
서버를 켤 때 옵션으로 준다([D-0017](decisions/0017-route-only-mode.md)). 아래 명령은 본 구현의 예정 모양이다.
```text
uv run cue-route serve                              분류하고 정리까지
uv run cue-route serve --route-only                 분류만. 정리하는 LLM을 부르지 않는다
uv run cue-route serve --route-only --router rule   모델을 하나도 부르지 않는다
```
