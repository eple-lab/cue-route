"""report 시험. 무엇: 이스케이프, 빈 목록, 끝나지 않은 실행, 같은 group_id, 바뀜 표시. 근거: docs/11-api.md 3절, D-0015. 이력: 2026-12-23 eple-lab (Claude) 처음 작성."""

from cue_route.report import eval_html, run_html

XSS = '<script>alert(1)</script>'
QUOTE = '그는 "네" 라고 말했다 \'작게\''


def _started(text=XSS, title="데이터 분석 기획 1강"):
    return {
        "type": "run_started",
        "run_id": "t",
        "lecture": {"id": "t", "title": title, "video_id": "x"},
        "cues": [],
        "segments": [{"id": "s001", "start": 3, "end": None, "text": text, "lines": 1}],
        "routes": [],
        "config_version": "cfg-1",
        "manual_version": "man-1",
        "router": "rule",
        "route_only": False,
        "threshold": 0.7,
        "unclear_threshold": 0.5,
        "joke_threshold": 0.5,
    }


def _decision(route="TASK", error=None):
    return {"type": "decision", "decision": {"segment_id": "s001", "route": route, "confidence": 0.9, "joke": 0.1,
                                              "unclear": 0.0, "refused": False, "reason": "짧은 이유", "rule": "3.1",
                                              "router": "rule", "model": None, "error": error}}


def _outcome(action="HANDLE", route="TASK", handoff=None):
    return {"type": "outcome", "outcome": {"segment_id": "s001", "action": action, "route": route,
                                            "handoff": handoff, "rechecked": False}}


def _result(gid="g001", output=None, status="done", warnings=(), route="TASK", action="HANDLE", start=3):
    return {"type": "result", "result": {"group_id": gid, "segment_ids": ["s001"], "start": start, "route": route,
                                          "action": action, "status": status, "output": output,
                                          "warnings": list(warnings), "tool_calls": [], "model": "m", "picked_by_human": False}}


def _checklist(task):
    return {"kind": "checklist", "items": [{"task": task, "due_text": "", "due_date": None, "status": "no_deadline"}]}


def test_run_html_escapes_script_and_quotes():
    html = run_html([_started(text=XSS + QUOTE, title=XSS), _decision(), _outcome(), _result(output=_checklist(QUOTE))])
    assert XSS not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "&quot;네&quot;" in html
    assert "&#x27;작게&#x27;" in html
    assert '"네"' not in html


def test_run_html_empty_list_still_a_page():
    html = run_html([])
    assert html.startswith("<!DOCTYPE html>")
    assert "진행 중" in html
    assert "정리 결과가 아직 없어요" in html


def test_run_html_unfinished_run_opens_and_shows_partial_results():
    html = run_html([_started(), _decision(), _outcome(), _result(output=_checklist("중간 할 일"))])
    assert "아직 끝나지 않았어요" in html
    assert "중간 할 일" in html
    assert "걸린 시간" in html


def test_run_html_failed_run_shows_message():
    html = run_html([_started(), {"type": "run_failed", "message": "라우터 키를 확인해 주세요"}])
    assert "라우터 키를 확인해 주세요" in html
    assert "실패" in html


def test_run_html_same_group_id_later_wins():
    first = _result(output={"kind": "qa_pairs", "pairs": [{"question": "첫번째 질문", "answer": None}]})
    later = _result(output={"kind": "qa_pairs", "pairs": [{"question": "나중 질문", "answer": "답"}]})
    html = run_html([_started(), first, later])
    assert "나중 질문" in html
    assert "첫번째 질문" not in html


def test_run_html_has_no_external_addresses():
    html = run_html([_started(), _decision(), _outcome(), _result(output=_checklist("할 일"))])
    assert "http://" not in html and "https://" not in html
    assert " src=" not in html


def test_run_html_warning_and_failure_are_shown_with_text():
    res = _result(status="failed", warnings=["원문에 없는 숫자가 있어요: 30"], output=None)
    html = run_html([_started(), res])
    assert "원문에 없는 숫자가 있어요: 30" in html
    assert "정리에 실패했어요" in html


def test_eval_html_empty_rows_and_summary():
    html = eval_html([], {})
    assert html.startswith("<!DOCTYPE html>")
    assert "틀린 것만" in html


def test_eval_html_marks_changed_rows_only():
    rows = [
        {"id": "a", "text": "글 하나", "gold_route": "TASK", "route": "TASK", "action": "HANDLE", "confidence": 0.9},
        {"id": "b", "text": "글 둘", "gold_route": "QNA", "route": "QNA", "action": "HANDLE", "confidence": 0.9},
    ]
    previous = [
        {"id": "a", "route": "QNA", "action": "HANDLE"},
        {"id": "b", "route": "QNA", "action": "HANDLE"},
    ]
    html = eval_html(rows, {"title": "비교"}, previous)
    # 행 a만 바뀌었다. 스타일 규칙의 글자와 섞이지 않도록 tr 시작 부분으로 센다.
    assert html.count('<tr data-row data-wrong="0" data-changed="1"') == 1
    assert html.count('<tr data-row data-wrong="0" data-changed="0"') == 1
    assert html.count("바뀜") >= 1
    assert "이전 질의응답" in html


def test_eval_html_wrong_rows_and_escaping():
    rows = [{"id": "c", "text": XSS + QUOTE, "gold_route": "TASK", "route": "QNA", "action": "HANDLE",
             "confidence": 0.4, "prev_text": "앞", "next_text": "뒤", "reason": QUOTE}]
    html = eval_html(rows, {"title": XSS, "router": QUOTE})
    assert XSS not in html
    assert 'data-wrong="1"' in html
    assert "&quot;" in html and "&#x27;" in html


def test_eval_html_shows_thresholds_and_confusion_when_given():
    summary = {
        "title": "평가",
        "classification": {"n": 2, "accuracy": 0.5, "macro_f1": 0.4,
                           "per_label": {"TASK": {"precision": 1.0, "recall": 0.5, "f1": 0.66, "support": 2}},
                           "confusion": {"TASK": {"TASK": 1, "없음": 1}}},
        "handoff": {"review_caught": 1, "review_total": 2, "clear_sent_to_review": 0, "clear_total": 2,
                    "auto_total": 1, "auto_correct": 1, "auto_precision": 1.0},
        "thresholds": [{"threshold": 0.7, "review_caught": 1, "review_total": 2, "clear_sent_to_review": 0,
                        "clear_total": 2, "auto_total": 1, "auto_correct": 1, "auto_precision": None}],
    }
    html = eval_html([], summary)
    assert "혼동 행렬" in html
    assert "확신도 기준별 넘기기" in html
    assert "100.0%" in html
    assert "-</td>" in html  # 자동 처리 정확도 없음
