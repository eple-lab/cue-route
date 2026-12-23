"""붙여넣은 유튜브 대본과 주소를 읽는다.

하는 일
1. "0:06" 다음 줄에 글이 오는 모양과 "0:06 글" 모양을 읽어 Cue 목록으로 만든다.
2. 빈 입력, 시간이 없는 입력, 시간이 거꾸로 가는 입력, 너무 긴 입력을 거절한다.
3. 유튜브 주소에서 11자 영상 번호를 꺼낸다. 유튜브가 아닌 주소는 거절한다.

근거: docs/poc/04-transcript-merge.md · D-0006

이력
2026-12-23  eple-lab (Claude)  처음 작성
2026-12-23  eple-lab (Claude)  유튜브에서 복사하면 시각에 붙어 나오는 읽기용 글을 떼어 냄
"""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from cue_route.models import Cue

STAMP = re.compile(r"^\s*((?:[0-9]{1,2}:)?[0-9]{1,2}:[0-5][0-9])(?:\s+(.*))?$")
GLUED = re.compile(r"^\s*((?:[0-9]{1,2}:)?[0-9]{1,2}:[0-5][0-9])(.+)$")
SPOKEN = re.compile(
    r"(?:([0-9]{1,2})\s*시간)?\s*(?:([0-9]{1,2})\s*분)?\s*(?:([0-9]{1,2})\s*초)?"
    r"|(?:([0-9]{1,2}) hours?,?)? ?(?:([0-9]{1,2}) minutes?,?)? ?(?:([0-9]{1,2}) seconds?)?")
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
MAX_INPUT = 200_000


class TranscriptError(ValueError):
    """메시지는 화면에 그대로 보인다."""


class VideoUrlError(ValueError):
    """메시지는 화면에 그대로 보인다."""


def _seconds(stamp: str) -> int:
    total = 0
    for part in stamp.split(":"):
        total = total * 60 + int(part)
    return total


def _spoken(line: str) -> int | None:
    """유튜브가 시각 옆에 붙이는 읽기용 글이면 그 초. 아니면 None."""
    found = SPOKEN.fullmatch(line)
    if not found or not any(found.groups()):
        return None
    hours, minutes, seconds = (int(found[i] or found[i + 3] or 0) for i in (1, 2, 3))
    return hours * 3600 + minutes * 60 + seconds


def _labels(t: int) -> list[str]:
    """그 시각에 유튜브가 붙이는 읽기용 글. 화면에는 안 보이지만 복사하면 시각과 본문 사이에 붙어 나온다."""
    values = [(t // 3600, "hour", "시간"), (t % 3600 // 60, "minute", "분"), (t % 60, "second", "초")]
    used = [v for v in values if v[0]] or values[-1:]
    english = ", ".join(f"{n} {word}{'' if n == 1 else 's'}" for n, word, _ in used)
    return [english, " ".join(f"{n}{word}" for n, _, word in used)]


def _unglue(line: str) -> str:
    """"0:066 seconds글"을 "0:06 글"로. 읽기용 글이 시각과 정확히 맞을 때만 떼어 본문의 숫자를 지킨다."""
    found = GLUED.match(line)
    if found:
        rest = found[2].lstrip()
        for label in _labels(_seconds(found[1])):
            if rest.startswith(label):
                return f"{found[1]} {rest[len(label):].strip()}"
    return line


def _rows(lines: list[str]) -> list[tuple[int, list[str]]]:
    """(초, 글 조각들) 목록. 입력 전체의 모양을 먼저 정한다."""
    stamps = {i: (_seconds(m[1]), (m[2] or "").strip()) for i, line in enumerate(lines) if (m := STAMP.match(line))}
    bare = [i for i, (_, rest) in stamps.items() if not rest]
    with_text = len(stamps) - len(bare)
    # 시각만 있는 줄이 더 많으면 두 줄 모양. 같으면 첫 시각 줄을 따른다
    two_line = len(bare) > with_text or (len(bare) == with_text and bool(bare) and bare[0] == min(stamps))
    times = [i for i in stamps if not two_line or i in bare]
    following = {i: stamps[j][0] for i, j in zip(times, times[1:])}

    rows: list[tuple[int, list[str]]] = []
    after_bare = False  # 바로 앞 줄이 시각만 있는 시각 줄인지
    for i, line in enumerate(lines):
        words = line.strip()
        if not words:
            continue
        is_time = i in times
        if is_time and rows:
            t, prev, nxt = stamps[i][0], rows[-1][0], following.get(i)
            outside = nxt is not None and prev <= nxt < t  # 뒤 시각보다 혼자 앞서 있다
            if two_line:  # 시각 바로 다음의 시각은 흐름에 안 맞으면 글이다
                is_time = not (after_bare and (t < prev or outside))
            else:  # 앞뒤는 순서가 맞는데 이 줄만 어긋나면 이어지는 글이다
                is_time = not (outside or (nxt is not None and t < prev <= nxt))
        if is_time:
            t, rest = stamps[i]
            rows.append((t, [rest]))
            after_bare = not rest
            continue
        if not rows:
            raise TranscriptError("대본 첫 줄에 시간이 없어요. 시간과 글을 함께 붙여넣어 주세요")
        if not (after_bare and _spoken(words) == rows[-1][0]):
            rows[-1][1].append(words)
        after_bare = False
    return rows


def parse_transcript(text: str) -> list[Cue]:
    if not text or not text.strip("\ufeff \t\r\n"):
        raise TranscriptError("대본이 비어 있어요")
    if len(text) > MAX_INPUT:
        raise TranscriptError("대본이 너무 길어요. 20만 자까지 넣을 수 있어요")
    rows = _rows([_unglue(line) for line in text.lstrip("\ufeff").splitlines()])
    if not rows:
        raise TranscriptError("대본이 비어 있어요")
    cues = [Cue(t=t, text=joined) for t, parts in rows if (joined := " ".join(p for p in parts if p))]
    if not cues:
        raise TranscriptError("시간만 있고 글이 없어요")
    if any(a.t > b.t for a, b in zip(cues, cues[1:])):
        raise TranscriptError("시간 순서가 맞지 않아요")
    return cues


def parse_video_id(url: str) -> str:
    bad = VideoUrlError("유튜브 영상 주소를 확인해 주세요. https로 시작하는 주소만 쓸 수 있어요")
    try:
        parts = urlsplit((url or "").strip())
        host = parts.hostname or ""
    except ValueError:
        raise bad from None
    # netloc이 호스트와 다르면 아이디나 포트가 끼어 있는 주소다
    if parts.scheme != "https" or parts.netloc.lower() != host:
        raise bad
    path = parts.path.strip("/").split("/")
    video_id = ""
    if host == "youtu.be" and len(path) == 1:
        video_id = path[0]
    elif host in YOUTUBE_HOSTS:
        if path == ["watch"]:
            video_id = parse_qs(parts.query).get("v", [""])[0]
        elif len(path) == 2 and path[0] in {"embed", "live", "shorts"}:
            video_id = path[1]
    if not VIDEO_ID.fullmatch(video_id):
        raise bad
    return video_id
