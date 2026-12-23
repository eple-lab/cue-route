"""채점: 코드로 보는 기준과 채점 모델의 답 읽기."""
from datetime import date

import pytest

from cue_route.grading import Verdict, code_checks, grade
from cue_route.models import ChecklistItem, ChecklistOutput, NoteOutput, QAOutput, QAPair


class Judge:
    provider = model = "fake"

    def __init__(self, include, exclude, invented=()):
        self.verdict = Verdict(include=include, exclude=exclude, invented=list(invented))

    def structured(self, system, user, schema):
        self.user = user
        return self.verdict


def item(**kw):
    return ChecklistOutput(items=[ChecklistItem(**({"task": "표 만들기", "status": "no_deadline"} | kw))])


NOTE = NoteOutput(title="평균", body="모두 더해 나눈 값")


def test_pass_needs_every_criterion():
    ask = dict(route="CONCEPT", output=NOTE, source="평균은 모두 더해 나눈 값이에요", include=["더해 나눔"], exclude=["곱함"])
    assert grade(Judge([True], [False]), **ask)["passed"]
    assert not grade(Judge([False], [False]), **ask)["passed"]
    assert not grade(Judge([True], [True]), **ask)["passed"]
    assert grade(Judge([True], [False], ["없는 말"]), **ask)["problems"]["grounded"] == ["없는 말"]


def test_wrong_count_is_not_trusted():
    with pytest.raises(ValueError):
        grade(Judge([True, True], []), route="CONCEPT", output=NOTE, source="", include=["하나"], exclude=[])


@pytest.mark.parametrize(("route", "output", "criterion"), [
    ("QNA", NOTE, "format"),
    ("CONCEPT", NoteOutput(title=" ", body="글"), "format"),
    ("TASK", item(due_date=date(2026, 12, 18), due_text="금요일까지"), "format"),
    ("TASK", item(due_date=date(2026, 12, 18), due_text="목요일까지", status="dated"), "grounded"),
    ("TASK", item(due_date=date(2026, 12, 18), status="dated"), "grounded"),
    ("QNA", QAOutput(pairs=[QAPair(question="몇 점?", answer="90점")]), "grounded"),
])
def test_code_finds(route, output, criterion):
    assert code_checks(route, output, "금요일까지 표를 만들어 오세요")[criterion]


def test_code_accepts_good_answers():
    good = item(due_date=date(2026, 12, 18), due_text="금요일 까지", status="dated")
    assert not any(code_checks("TASK", good, "금요일까지 표를 만들어 오세요").values())
