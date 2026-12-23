"""붙여넣은 유튜브 대본과 주소를 읽는다.

하는 일
1. "0:06" 다음 줄에 글이 오는 모양과 "0:06 글" 모양을 읽어 Cue 목록으로 만든다.
2. 빈 입력, 시간이 없는 입력, 시간이 거꾸로 가는 입력, 너무 긴 입력을 거절한다.
3. 유튜브 주소에서 11자 영상 번호를 꺼낸다. 유튜브가 아닌 주소는 거절한다.

근거: docs/poc/04-transcript-merge.md · D-0006

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from cue_route.models import Cue

STAMP = re.compile(r"^\s*((?:[0-9]{1,2}:)?[0-9]{1,2}:[0-5][0-9])(?:\s+(.*))?$")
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


def parse_transcript(text: str) -> list[Cue]:
    if not text or not text.strip("\ufeff \t\r\n"):
        raise TranscriptError("대본이 비어 있어요")
    if len(text) > MAX_INPUT:
        raise TranscriptError("대본이 너무 길어요. 20만 자까지 넣을 수 있어요")
    rows: list[tuple[int, list[str]]] = []
    for line in text.lstrip("\ufeff").splitlines():
        found = STAMP.match(line)
        if found:
            rows.append((_seconds(found[1]), [(found[2] or "").strip()]))
        elif line.strip():
            if not rows:
                raise TranscriptError("대본 첫 줄에 시간이 없어요. 시간과 글을 함께 붙여넣어 주세요")
            rows[-1][1].append(line.strip())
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
