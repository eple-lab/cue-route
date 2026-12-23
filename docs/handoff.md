# 이어받기 노트

기준: 2026-12-24. **본 구현이 데모 대본으로 처음부터 끝까지 돌고, [보고서](../REPORT.md)를 썼다.** **MVP가 끝났다.** holdout에서 세 목표를 넘었다([평가 기록](12-evaluation-log.md) 9절).

## 지금 상태
- 서버, 라우터 3개, 한 번 더 읽기, 처리기 3개, 도구 3개, React 화면, 기록과 HTML 보고서가 있다.
- 테스트: 파이썬 491개, 화면 165개, 확장 프로그램 14개. 모델을 부르지 않는다.
- 실제로 불러 본 것: Decisions(`gpt-6-luna`), Claude CLI(`claude-sonnet-5-6`), OpenAI(`gpt-6.2-sol`, 다시 읽기만). **Gemini는 키가 없어 불러 보지 못했다.**
- 기본 라우터는 Decisions([D-0023](decisions/0023-router-and-goals.md)).
- 분류 기준은 매뉴얼 판 3([D-0024](decisions/0024-questions-and-emphasis.md)). 보고서의 holdout 점수는 판 2의 값이다.
- [공개 데모](https://eple-lab.github.io/cue-route/)가 열려 있다. `web/`이 바뀐 커밋을 main에 push하면 테스트를 거쳐 다시 배포된다.

## 다음 할 일
1. 2차 평가셋의 갈린 4건(Q-22)을 eple이 정한다.
2. 비메오 조사, 짬 날 때([계획](13-transcript-extractor.md)).
3. 3차 평가셋: 실제 강의에서 나온 모양으로.

## 지킬 것
- holdout은 이미 열었다. **고친 뒤 같은 holdout으로 다시 재서 최종 점수라고 하지 않는다.**
- 실제 강의 대본은 `result/`에만 둔다.
- eple의 Chrome을 열기 전에는 꼭 먼저 묻는다.

## 알아 둘 것
- 같은 대본도 실행마다 시간이 다르다. 데모 대본은 15~28초가 걸렸다. 대부분 Claude CLI를 기다리는 시간이다.
- 데모 대본은 예시 영상의 실제 말이 아니다. 공개 데모를 만들 때는 남의 영상과 짝짓지 않는다.
- 서버를 끌 때는 켠 창에서 Ctrl+C. 정리하는 중이면 끝날 때까지 기다릴 수 있다.

## 읽을 순서
[매뉴얼](manual/transcript-manual.md) → [라우팅 기준](03-routing.md) → [아키텍처](02-architecture.md) → [서버와 화면의 약속](11-api.md) → [평가 기록](12-evaluation-log.md)
