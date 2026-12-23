"""라우팅과 넘기기 채점. 라이브러리 없이 손으로 계산한다.

하는 일
1. classification: 정확도, macro F1, 범주별 precision·recall·F1, 혼동 행렬.
2. handoff: 검토 대기로 보낸 것이 맞았는지, 자동 처리한 것이 맞았는지.
3. threshold_table: 확신도 기준을 바꿔 넘기기만 다시 계산한다. 모델을 다시 부르지 않는다.

근거: docs/04-evaluation.md 2절 · D-0015

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from cue_route.models import OUT_OF_SCOPE, REVIEW

HANDLE = "HANDLE"
NONE_LABEL = "없음"  # 예측이 없거나 모르는 값일 때 혼동 행렬의 칸


def _pred(row: dict, labels: Sequence[str]) -> str:
    route = row.get("route")
    return route if route in labels else NONE_LABEL


def classification(rows: Iterable[dict], labels: Sequence[str]) -> dict:
    gold_rows = [r for r in rows if r.get("gold_route") is not None]
    confusion: dict[str, dict[str, int]] = {}
    correct = 0
    for r in gold_rows:
        gold, pred = r["gold_route"], _pred(r, labels)
        cell = confusion.setdefault(gold, {})
        cell[pred] = cell.get(pred, 0) + 1
        if pred != NONE_LABEL and pred == gold:
            correct += 1

    per_label: dict[str, dict] = {}
    f1s: list[float] = []
    for label in labels:
        tp = confusion.get(label, {}).get(label, 0)
        support = sum(confusion.get(label, {}).values())
        predicted = sum(cell.get(label, 0) for cell in confusion.values())
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_label[label] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
        f1s.append(f1)

    n = len(gold_rows)
    return {
        "n": n,
        "accuracy": correct / n if n else None,
        "macro_f1": sum(f1s) / len(labels) if labels else 0.0,
        "per_label": per_label,
        "confusion": confusion,
    }


def _handoff_counts(rows: Sequence[dict], actions: Sequence[str]) -> dict:
    review_total = review_caught = clear_total = clear_sent = 0
    auto_total = auto_correct = 0
    for r, action in zip(rows, actions):
        if r["gold_action"] == REVIEW:
            review_total += 1
            review_caught += action == REVIEW
        else:
            clear_total += 1
            clear_sent += action == REVIEW
        if action == HANDLE:
            auto_total += 1
            if r["gold_action"] == HANDLE and r.get("route") is not None and r.get("route") == r.get("gold_route"):
                auto_correct += 1
    return {
        "review_total": review_total,
        "review_caught": review_caught,
        "clear_total": clear_total,
        "clear_sent_to_review": clear_sent,
        "auto_total": auto_total,
        "auto_correct": auto_correct,
        "auto_precision": auto_correct / auto_total if auto_total else None,
    }


def handoff(rows: Sequence[dict]) -> dict:
    return _handoff_counts(rows, [r["action"] for r in rows])


def _decide(row: dict, threshold: float, unclear_threshold: float, joke_threshold: float, guard_joke: set[str]) -> str:
    route = row.get("route")
    if route is None or row.get("refused"):
        return REVIEW
    if row["confidence"] < threshold or row["unclear"] >= unclear_threshold:
        return REVIEW
    if row["joke"] >= joke_threshold and route in guard_joke:
        return REVIEW
    if route == OUT_OF_SCOPE:
        return OUT_OF_SCOPE
    return HANDLE


def threshold_table(
    rows: Sequence[dict],
    thresholds: Iterable[float],
    *,
    unclear_threshold: float,
    joke_threshold: float,
    guard_joke: set[str],
) -> list[dict]:
    table = []
    for t in thresholds:
        actions = [_decide(r, t, unclear_threshold, joke_threshold, guard_joke) for r in rows]
        table.append({"threshold": t, **_handoff_counts(rows, actions)})
    return table
