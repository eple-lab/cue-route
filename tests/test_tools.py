"""도구 테스트. 날짜는 달력으로 확인한 값이다(2026-12-16은 수요일)."""
from datetime import date

import pytest
from pydantic import ValidationError

from cue_route.models import Group, Segment
from cue_route.ports import HandlerContext
from cue_route.tools import TOOLS
from cue_route.tools.dates import resolve_date, sino_to_int

BASE = date(2026, 12, 16)


@pytest.mark.parametrize("text, expected", [
    ("오늘", date(2026, 12, 16)),
    ("내일", date(2026, 12, 17)),
    ("모레", date(2026, 12, 18)),
    ("내일모레", date(2026, 12, 18)),
    ("내일 모레까지", date(2026, 12, 18)),
    ("글피", date(2026, 12, 19)),
    ("이번 주 금요일", date(2026, 12, 18)),
    ("이번 금요일", date(2026, 12, 18)),
    ("다음 주 화요일", date(2026, 12, 22)),
    ("다음주 화요일 밤 12시까지", date(2026, 12, 22)),
    ("다다음 주 월요일", date(2026, 12, 28)),
    ("금요일까지", date(2026, 12, 18)),
    ("수요일까지", date(2026, 12, 16)),
    ("화요일", date(2026, 12, 22)),
    ("목요일 8시", date(2026, 12, 17)),
    ("이번 달 말일", date(2026, 12, 31)),
    ("다음 달 삼일", date(2027, 1, 3)),
    ("3월 7일", date(2027, 3, 7)),
    ("12월 16일", date(2026, 12, 16)),
    ("3월 7일(일요일)", date(2027, 3, 7)),
    ("삼월 둘째 주 토요일", date(2027, 3, 13)),
    ("3월 두 번째 주 토요일", date(2027, 3, 13)),
    ("사흘 뒤", date(2026, 12, 19)),
    ("3일 후", date(2026, 12, 19)),
    ("2주 뒤", date(2026, 12, 30)),
    ("일주일 뒤", date(2026, 12, 23)),
    ("십이월 십팔일", date(2026, 12, 18)),
    ("2월 29일", date(2028, 2, 29)),
])
def test_resolve_date(text, expected):
    assert resolve_date(text, BASE) == expected


@pytest.mark.parametrize("text", [
    "", "   ", "곧", "나중에", "2월 30일", "13월 1일", "18일까지", "다음 주", "다음 금요일",
    "지난 금요일", "매주 금요일", "삼월 마지막 주 토요일", "토요일이나 일요일", "오늘부터 금요일까지",
    "3월 7일 금요일", "9999999일 뒤", "오늘날", "<script>", "내일" * 500, "이번 주말",
])
def test_resolve_date_unknown(text):
    assert resolve_date(text, BASE) is None


def test_no_base():
    assert resolve_date("내일", None) is None


def test_sino():
    assert [sino_to_int(w) for w in ("구십구", "백", "삼만", "영")] == [99, 100, 30000, 0]
    assert sino_to_int("일이") is None and sino_to_int("") is None


SEGMENTS = [Segment(id=f"s{i:03d}", start=i * 70, text=f"{i}번 조각 (a+b)*", lines=1) for i in range(1, 9)]
GROUP = Group(id="g001", route="CONCEPT", segments=SEGMENTS[3:5])
CTX = HandlerContext(llm=None, segments=SEGMENTS, uploaded_on=None, today=BASE, tools=())


def run(name, **args):
    tool = TOOLS[name]
    return tool.run(tool.input_model(**args), CTX, GROUP)


def test_get_context():
    out = run("get_context", before=1, after=2)
    assert out.splitlines() == ["[03:30] 3번 조각 (a+b)*", "[07:00] 6번 조각 (a+b)*", "[08:10] 7번 조각 (a+b)*"]
    assert "없어요" in run("get_context", before=0, after=0)


def test_search_is_plain_text():
    assert len(run("search_transcript", query="(a+b)*").splitlines()) == 5
    assert "없어요" in run("search_transcript", query=".*")
    assert "두 글자" in run("search_transcript", query="  ")


def test_resolve_tool_without_upload_date():
    assert "계산할 수 없어요" in run("resolve_date", text="내일")


@pytest.mark.parametrize("name, args", [
    ("get_context", {"before": 6}), ("get_context", {"after": -1}), ("get_context", {"path": "x"}),
    ("search_transcript", {"query": "a"}), ("search_transcript", {"query": "가" * 41}),
    ("resolve_date", {"text": ""}),
])
def test_bad_input(name, args):
    with pytest.raises(ValidationError):
        TOOLS[name].input_model(**args)


@pytest.mark.parametrize("text, expected", [
    ("올해 12월 1일", date(2026, 12, 1)),
    ("올해 3월 5일", date(2026, 3, 5)),
    ("내년 3월 5일", date(2027, 3, 5)),
    ("차주 금요일", date(2027, 1, 1)),
    ("내주 금요일까지", date(2027, 1, 1)),
    ("금요일 전날", date(2026, 12, 24)),
    ("12월 31일 전날", date(2026, 12, 30)),
    ("12월 31일 하루 전까지", date(2026, 12, 30)),
    ("금요일 전까지", date(2026, 12, 25)),
    ("내일 오후 6시 30분까지", date(2026, 12, 24)),
    ("오늘 자정까지", date(2026, 12, 23)),
    ("오늘 중으로", date(2026, 12, 23)),
])
def test_resolve_date_modifiers(text, expected):
    assert resolve_date(text, date(2026, 12, 23)) == expected


@pytest.mark.parametrize("text", [
    "금요일 이틀 전", "금요일쯤", "금요일 이후", "금요일 전주", "금요일 다음 날", "내일 지나서",
    "올해 금요일", "전날", "금요일 무렵", "12월 31일 일주일 전",
])
def test_resolve_date_unknown_modifier(text):
    assert resolve_date(text, date(2026, 12, 23)) is None
