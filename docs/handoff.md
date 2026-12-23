# 이어받기 노트

기준: 2026-12-23. PoC, 평가셋, 분류 매뉴얼, 화면 시안까지 있고 본 구현은 시작하지 않았다.

## 지금 상태
- 커밋 `9925d8d`, `62048d0`, `083315d`. push는 하지 않았다. 그 뒤의 변경은 커밋 전이다.
- 분류 기준의 정본은 [영상 대본 분류 매뉴얼](manual/transcript-manual.md)이다. 라우터 지시문은 여기서 만든다.
- 1차 평가셋: 조정용 24, holdout 24. 라벨 48건 일치.
- 강의 화면 시안 1이 `draft/mockups/lecture-v1.html`에 있다(커밋 안 함).

## 다음 할 일
1. 시안과 [열린 질문](08-open-questions.md) Q-12(자르는 방법)를 확인받는다.
2. [개발 계획](06-plan.md) 순서 2: 읽기, 자르기, 설정, 그래프, 넘기기, 기록.
3. 라우터 3개를 조정용으로 비교한다.

## 지킬 것
- **`data/evalset/v1-holdout.jsonl`을 열지 않는다.** 라우터와 목표를 정한 뒤 한 번만 채점한다.
- 평가셋의 문장을 매뉴얼의 예로 옮기지 않는다.
- 실제 강의 대본은 `result/`에만 둔다.
- eple의 Chrome을 열기 전에는 꼭 먼저 묻는다.

## 읽을 순서
[개요](00-overview.md) → [매뉴얼](manual/transcript-manual.md) → [라우팅 기준](03-routing.md) → [평가 계획](04-evaluation.md) → [모델과 실행 옵션](09-models.md) → [결정 기록](decisions/README.md)
