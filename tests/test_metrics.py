"""metrics 시험. 무엇: 손으로 계산한 8행 예와 비교, 빈 목록, 거절. 근거: docs/04-evaluation.md 2절. 이력: 2026-12-23 eple-lab (Claude) 처음 작성."""

import pytest

from cue_route.metrics import classification, handoff, threshold_table


def _row(**kw):
    base = {
        "gold_route": None,
        "gold_action": "HANDLE",
        "route": None,
        "action": "HANDLE",
        "confidence": 0.9,
        "joke": 0.0,
        "unclear": 0.0,
        "refused": False,
    }
    base.update(kw)
    return base


# 손 계산용 8행. 정답 있는 조각은 r1~r4, r7 (5건). 검토 대기 정답은 r5, r6, r8 (3건).
ROWS = [
    _row(id="r1", gold_route="TASK", route="TASK", confidence=0.9, joke=0.6),
    _row(id="r2", gold_route="TASK", route="QNA", confidence=0.8),
    _row(id="r3", gold_route="QNA", route="QNA", confidence=0.95),
    _row(id="r4", gold_route="CONCEPT", route=None, action="REVIEW", confidence=0.0),
    _row(id="r5", gold_action="REVIEW", route="CONCEPT", action="REVIEW", confidence=0.3),
    _row(id="r6", gold_action="REVIEW", route="TASK", action="HANDLE", confidence=0.6),
    _row(id="r7", gold_route="CONCEPT", route="CONCEPT", confidence=0.7),
    _row(id="r8", gold_action="REVIEW", route=None, action="REVIEW", confidence=0.0),
]
LABELS = ["TASK", "QNA", "CONCEPT", "OUT_OF_SCOPE"]


def test_classification_hand_computed_example():
    c = classification(ROWS, LABELS)
    assert c["n"] == 5
    assert c["accuracy"] == pytest.approx(3 / 5)
    assert c["per_label"]["TASK"] == pytest.approx({"precision": 1.0, "recall": 0.5, "f1": 2 / 3, "support": 2})
    assert c["per_label"]["QNA"] == pytest.approx({"precision": 0.5, "recall": 1.0, "f1": 2 / 3, "support": 1})
    assert c["per_label"]["CONCEPT"] == pytest.approx({"precision": 1.0, "recall": 0.5, "f1": 2 / 3, "support": 2})
    # OUT_OF_SCOPE는 정답도 예측도 없으므로 F1 0. 네 범주 평균 = (2/3 × 3) / 4 = 0.5
    assert c["per_label"]["OUT_OF_SCOPE"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0, "support": 0}
    assert c["macro_f1"] == pytest.approx(0.5)


def test_classification_confusion_counts_missing_route_as_none_label():
    c = classification(ROWS, LABELS)
    assert c["confusion"] == {
        "TASK": {"TASK": 1, "QNA": 1},
        "QNA": {"QNA": 1},
        "CONCEPT": {"없음": 1, "CONCEPT": 1},
    }


def test_classification_unknown_route_counts_as_wrong():
    rows = [_row(gold_route="TASK", route="모르는 값"), _row(gold_route="TASK", route="TASK")]
    c = classification(rows, ["TASK"])
    assert c["accuracy"] == pytest.approx(0.5)
    assert c["confusion"] == {"TASK": {"없음": 1, "TASK": 1}}


def test_classification_macro_is_mean_over_all_labels():
    rows = [_row(gold_route="TASK", route="TASK")]
    c = classification(rows, ["TASK", "QNA"])
    assert c["macro_f1"] == pytest.approx(0.5)  # QNA는 정답도 예측도 없어 0


def test_classification_empty_rows():
    c = classification([], LABELS)
    assert c["n"] == 0
    assert c["accuracy"] is None
    assert c["macro_f1"] == 0.0
    assert c["confusion"] == {}


def test_classification_empty_labels():
    c = classification([_row(gold_route="TASK", route="TASK")], [])
    assert c["macro_f1"] == 0.0
    assert c["accuracy"] == pytest.approx(0.0)


def test_handoff_hand_computed_example():
    h = handoff(ROWS)
    assert h["review_total"] == 3  # r5, r6, r8
    assert h["review_caught"] == 2  # r6은 자동 처리로 넘어감
    assert h["clear_total"] == 5
    assert h["clear_sent_to_review"] == 1  # r4
    assert h["auto_total"] == 5  # r1, r2, r3, r6, r7
    assert h["auto_correct"] == 3  # r1, r3, r7 (r2는 범주 틀림, r6은 검토 대기 정답)
    assert h["auto_precision"] == pytest.approx(0.6)


def test_handoff_empty_rows_has_no_precision():
    h = handoff([])
    assert h["auto_total"] == 0
    assert h["auto_precision"] is None
    assert h["review_caught"] == 0


def test_threshold_table_hand_computed_example():
    table = threshold_table(ROWS, [0.5, 0.85], unclear_threshold=0.5, joke_threshold=0.5, guard_joke={"TASK"})
    low, high = table
    assert low["threshold"] == 0.5
    # r1은 농담 구간이라 넘김, r4·r8은 범주 없음, r5는 확신도 0.3이라 넘김
    assert low["review_caught"] == 2
    assert low["clear_sent_to_review"] == 2  # r1, r4
    assert low["auto_total"] == 4  # r2, r3, r6, r7
    assert low["auto_precision"] == pytest.approx(0.5)  # r3, r7 맞음 / 4
    assert high["threshold"] == 0.85
    assert high["review_caught"] == 3  # r5, r6(확신도 0.6이라 넘김), r8
    assert high["clear_sent_to_review"] == 4  # r1, r2, r4, r7
    assert high["auto_total"] == 1  # r3만
    assert high["auto_precision"] == pytest.approx(1.0)


def test_threshold_table_refused_goes_to_review():
    row = _row(gold_route="TASK", route="TASK", confidence=0.99, refused=True)
    table = threshold_table([row], [0.5], unclear_threshold=0.5, joke_threshold=0.5, guard_joke=set())
    assert table[0]["auto_total"] == 0
    assert table[0]["clear_sent_to_review"] == 1


def test_threshold_table_unclear_at_threshold_goes_to_review():
    row = _row(gold_route="TASK", route="TASK", confidence=0.99, unclear=0.5)
    table = threshold_table([row], [0.5], unclear_threshold=0.5, joke_threshold=0.5, guard_joke=set())
    assert table[0]["auto_total"] == 0


def test_threshold_table_empty_rows():
    table = threshold_table([], [0.5, 0.7], unclear_threshold=0.5, joke_threshold=0.5, guard_joke=set())
    assert [t["auto_total"] for t in table] == [0, 0]
    assert all(t["auto_precision"] is None for t in table)
