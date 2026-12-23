"""RunLog 시험. 무엇: JSONL 쓰기·읽기, 쓰다 만 줄, 여러 스레드. 근거: D-0015. 이력: 2026-12-23 eple-lab (Claude) 처음 작성."""

import json
import threading

import pytest
from pydantic import BaseModel

from cue_route.runlog import RunLog, RunLogError


class FakeEvent(BaseModel):
    type: str = "fake"
    n: int = 0
    text: str = ""


def _lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def test_append_then_read_returns_all_after_zero(tmp_path):
    log = RunLog(tmp_path / "events.jsonl")
    log.append(FakeEvent(n=1, text="첫 줄"))
    log.append(FakeEvent(n=2, text="둘째 줄"))
    events, nxt = log.read(0)
    assert events == [{"type": "fake", "n": 1, "text": "첫 줄"}, {"type": "fake", "n": 2, "text": "둘째 줄"}]
    assert nxt == 2


def test_read_after_skips_seen_events(tmp_path):
    log = RunLog(tmp_path / "events.jsonl")
    for i in range(3):
        log.append(FakeEvent(n=i))
    events, nxt = log.read(2)
    assert [e["n"] for e in events] == [2]
    assert nxt == 3


def test_read_negative_after_is_zero(tmp_path):
    log = RunLog(tmp_path / "events.jsonl")
    log.append(FakeEvent(n=7))
    events, nxt = log.read(-5)
    assert [e["n"] for e in events] == [7]
    assert nxt == 1


def test_read_after_beyond_end_gives_empty_and_count(tmp_path):
    log = RunLog(tmp_path / "events.jsonl")
    log.append(FakeEvent())
    events, nxt = log.read(10)
    assert events == []
    assert nxt == 1


def test_empty_log_reads_nothing(tmp_path):
    log = RunLog(tmp_path / "sub" / "events.jsonl")
    assert log.read(0) == ([], 0)
    assert (tmp_path / "sub" / "events.jsonl").exists()


def test_each_append_is_one_line_on_disk_immediately(tmp_path):
    path = tmp_path / "events.jsonl"
    log = RunLog(path)
    log.append(FakeEvent(n=1))
    assert len(_lines(path)) == 1
    log.append(FakeEvent(n=2))
    assert len(_lines(path)) == 2


def test_special_characters_and_long_text_round_trip(tmp_path):
    path = tmp_path / "events.jsonl"
    text = '<script>alert(1)</script> "따옴표" \'작은따옴표\' 줄바꿈\n탭\t' + "가" * 5000
    RunLog(path).append(FakeEvent(text=text))
    events, _ = RunLog(path).read(0)
    assert events[0]["text"] == text
    assert len(_lines(path)) == 1


def test_reopen_loads_existing_events(tmp_path):
    path = tmp_path / "events.jsonl"
    RunLog(path).append(FakeEvent(n=1))
    RunLog(path).append(FakeEvent(n=2))
    events, nxt = RunLog(path).read(0)
    assert [e["n"] for e in events] == [1, 2]
    assert nxt == 2


def test_partial_last_line_is_dropped_and_writing_continues(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_bytes(b'{"type": "fake", "n": 1, "text": ""}\n{"type": "fake", "n": 2, "te')
    log = RunLog(path)
    events, nxt = log.read(0)
    assert [e["n"] for e in events] == [1]
    assert nxt == 1
    log.append(FakeEvent(n=3))
    lines = _lines(path)
    assert [json.loads(x)["n"] for x in lines] == [1, 3]


def test_file_with_only_partial_line_becomes_empty(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_bytes(b'{"type": "fa')
    log = RunLog(path)
    assert log.read(0) == ([], 0)
    log.append(FakeEvent(n=9))
    assert [json.loads(x)["n"] for x in _lines(path)] == [9]


def test_broken_complete_line_raises_without_content(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_bytes(b'{"secret": "SECRET-123" BROKEN\n')
    with pytest.raises(RunLogError) as info:
        RunLog(path)
    assert "SECRET-123" not in str(info.value)
    assert "1번째 줄" in str(info.value)


def test_threads_do_not_mix_lines(tmp_path):
    path = tmp_path / "events.jsonl"
    log = RunLog(path)

    def worker(k):
        for i in range(50):
            log.append(FakeEvent(n=k * 100 + i, text="나" * 200))

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    lines = _lines(path)
    parsed = [json.loads(x) for x in lines]  # 한 줄이라도 섞이면 여기서 실패
    assert len(parsed) == 400
    assert len({p["n"] for p in parsed}) == 400
    events, nxt = log.read(0)
    assert nxt == 400
