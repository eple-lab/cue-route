"""말끝 자르기."""
from pathlib import Path

from cue_route.models import Cue
from cue_route.segment import split_segments
from cue_route.transcript import parse_transcript


def cues(*rows):
    return [Cue(t=t, text=text) for t, text in rows]


def texts(*rows):
    return [s.text for s in split_segments(cues(*rows))]


def test_empty():
    assert split_segments([]) == []


def test_ending_gap_and_ids():
    out = split_segments(cues((0, "오늘은 표를"), (5, "만듭니다."), (10, "그리고 색을"), (25, "칠해요")))
    assert [(s.id, s.start, s.end, s.lines) for s in out] == [
        ("s001", 0, 10, 2), ("s002", 10, 25, 1), ("s003", 25, None, 1)]


def test_max_length():
    out = split_segments(cues(*[(i, "가" * 50) for i in range(10)]))
    assert max(len(s.text) for s in out) <= 160
    assert sum(s.lines for s in out) == 10
    assert texts((0, "가" * 1000)) == ["가" * 1000]


def test_question_joins_next_once():
    for question in ("색은 뭐냐고 올라왔네요", "바꿔도 되냐고 하시는데", "왜 그럴까요", "어디 있나요", "뭐부터 하느냐", "맞죠?"):
        assert len(texts((0, question), (6, "됩니다."))) == 1, question
    assert texts((0, "될까요"), (3, "그럼 저건 될까요"), (6, "됩니다.")) == ["될까요 그럼 저건 될까요", "됩니다."]


def test_question_not_joined_when_far_or_long():
    assert len(texts((0, "될까요"), (10, "됩니다."))) == 2
    assert len(texts((0, "가" * 150 + "까요"), (5, "나" * 100 + "다."))) == 2
    assert len(texts((0, "갈게요."), (5, "네."))) == 2


def test_demo_transcript():
    path = Path(__file__).resolve().parents[1] / "data/demo/transcript.txt"
    parsed = parse_transcript(path.read_text(encoding="utf-8"))
    out = split_segments(parsed)
    assert sum(s.lines for s in out) == len(parsed)
    joined = [s.text for s in out if "채팅에 엑셀 파일은" in s.text]
    assert len(joined) == 1 and "칸이 정해져 있으니까" in joined[0]
