# D-0009 라우터 후보와 고르는 방법

- 날짜: 2026-12-23 / 상태: **확인 대기**

## 배경
> eple: "라우터 돌리기 (Jev와 Decisions API 혹은 제삼)"

## 선택지
| 라우터 | 확신도 | 키 | 가격 (입력 100만 토큰) | 판단 |
| --- | --- | --- | --- | --- |
| 규칙(키워드) | 고정값 | 없음 | 0 | 비교 기준으로 넣는다 |
| Claude CLI Sonnet | 모델이 스스로 적음 | 없음(로그인) | 구독 사용량 | 넣는다. PoC 완료 |
| OpenAI Decisions API (`gpt-6-luna`) | 선택지별 확률과 함께 옴 | OpenAI 키 | $0.10, 출력 무료 | 넣는다. 키 확인 뒤 PoC |
| TypeSafe Jev | 확률과 함께 옴 | TypeSafe 키 새로 발급 | $0.042, 출력 무료 (2026-12-31까지 절반) | MVP 뒤. Decisions와 쓰는 방법이 비슷해 나중에 끼우기 쉽다 |
| 임베딩 + 가까운 예시 | 거리로 계산 | OpenAI 키 | $0.02 (`text-embedding-3-small`) | MVP 뒤. 정답 문장이 쌓여야 효과가 있다 |

## 결정 (제안)
1. **규칙, Claude CLI, Decisions 세 개를 같은 조정용 평가셋으로 비교한다.**
2. 고르는 순서: macro F1 → 애매한 조각을 검토 대기로 보낸 비율 → 시간.
3. 점수 차이가 한두 건이면 확신도가 애매함을 잘 드러내는 쪽을 고른다.
4. holdout은 고른 뒤에 한 번만 연다.
5. 비교 전까지 기본값은 `claude_cli`다.

## 근거
이전 고객 응대 라우터에서 같은 방식으로 비교한 결과(문의 77건, holdout):

| 라우터 | macro F1 | 시간 | 확신도 |
| --- | --- | --- | --- |
| LLM + 예시 + 세부 기준 | 0.935 | 23초 | 틀린 문의에도 0.9 이상을 적는 일이 많았다 |
| Decisions + 예시 + 세부 기준 | 0.896 | 8초 | 애매한 문의에서 내려갔다 |

주제가 달라 이 점수가 그대로 나온다고 볼 수 없다. 두 라우터의 차이는 3건이었다.

출처(2026-12-23 확인): https://developers.openai.com/api/docs/guides/decisions , https://developers.openai.com/api/docs/pricing , https://typesafe.ai/pricing , https://docs.typesafe.ai/models

## 확인할 것
- eple이 말한 키가 **OpenAI 키인지 OpenCode 키인지**. Decisions API는 OpenAI 키가 필요하다. OpenCode 키라면 이 라우터를 바로 쓸 수 없다.
- 공식 문서에 Decisions의 한국어 지원과 확신도 계산식은 적혀 있지 않다. 평가셋으로 직접 확인한다.
