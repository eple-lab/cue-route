# 이어받기 노트

기준: 2026-12-23. **본 구현이 데모 대본으로 처음부터 끝까지 돌고, [보고서](../REPORT.md)를 썼다.** **MVP가 끝났다.** holdout에서 세 목표를 넘었다([평가 기록](12-evaluation-log.md) 9절).

## 지금 상태
- 서버, 라우터 3개, 한 번 더 읽기, 처리기 3개, 도구 3개, React 화면, 기록과 HTML 보고서가 있다.
- 테스트: 파이썬 486개, 화면 152개, 확장 프로그램 14개. 모델을 부르지 않는다.
- 실제로 불러 본 것: Decisions(`gpt-6-luna`), Claude CLI(`claude-sonnet-5-6`), OpenAI(`gpt-6.2-sol`, 다시 읽기만). **Gemini는 키가 없어 불러 보지 못했다.**
- 기본 라우터는 Decisions([D-0023](decisions/0023-router-and-goals.md)).
- push는 하지 않았다.

## 다음 할 일
1. 매뉴얼 3.4(Q-21)를 정하고, 바꾸면 판 3으로 올린다.
2. 공개 데모: 녹화한 결과를 GitHub Pages에([D-0014](decisions/0014-demo-scope.md)). 남의 영상과 데모 대본을 짝짓지 않는다.
3. 비메오 조사([계획](13-transcript-extractor.md)).
4. 3차 평가셋: 실제 강의에서 나온 모양으로.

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
