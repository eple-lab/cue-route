# 이어받기 노트

기준: 2026-12-23. **본 구현이 데모 대본으로 처음부터 끝까지 돌고, [보고서](../REPORT.md)를 썼다.** holdout과 실제 강의 확인이 남았다.

## 지금 상태
- 서버, 라우터 3개, 한 번 더 읽기, 처리기 3개, 도구 3개, React 화면, 기록과 HTML 보고서가 있다.
- 테스트: 파이썬 469개, 화면 75개. 모델을 부르지 않는다.
- 실제로 불러 본 것: Decisions(`gpt-6-luna`), Claude CLI(`claude-sonnet-5-6`), OpenAI(`gpt-6.2-sol`, 다시 읽기만). **Gemini는 키가 없어 불러 보지 못했다.**
- 라우터 첫 비교는 [평가 기록](12-evaluation-log.md). 평가셋이 Sonnet에 유리해 아직 라우터를 정하지 않았다.
- push는 하지 않았다.

## 다음 할 일
1. eple이 실제 강의 대본을 다시 붙여넣어 본다(결과는 `result/`에만).
2. 갈린 2건(Q-15)을 받아 2차 평가셋을 `data/evalset/v2.jsonl`로 고정하고 라우터를 비교한다.
3. 목표 확정(Q-17) → holdout 한 번 → `REPORT.md` 4-5절.
4. 확장 프로그램([계획](13-transcript-extractor.md)).

## 지킬 것
- **`data/evalset/v1-holdout.jsonl`을 열지 않는다.** `scripts/evaluate.py --split holdout --open-holdout`은 한 번만 된다.
- 실제 강의 대본은 `result/`에만 둔다.
- eple의 Chrome을 열기 전에는 꼭 먼저 묻는다.

## 알아 둘 것
- 같은 대본도 실행마다 시간이 다르다. 데모 대본은 15~28초가 걸렸다. 대부분 Claude CLI를 기다리는 시간이다.
- 데모 대본은 예시 영상의 실제 말이 아니다. 공개 데모를 만들 때는 남의 영상과 짝짓지 않는다.
- 서버를 끌 때는 켠 창에서 Ctrl+C. 정리하는 중이면 끝날 때까지 기다릴 수 있다.

## 읽을 순서
[매뉴얼](manual/transcript-manual.md) → [라우팅 기준](03-routing.md) → [아키텍처](02-architecture.md) → [서버와 화면의 약속](11-api.md) → [평가 기록](12-evaluation-log.md)
