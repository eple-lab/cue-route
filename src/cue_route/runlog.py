"""실행 사건을 JSONL 파일에 한 줄씩 쌓고 읽는다.

하는 일
1. append: 사건 하나를 JSON 한 줄로 덧붙이고 바로 내린다(flush).
2. read(after): after번째부터 끝까지 사건을 돌려준다. 메모리에 들고 있어 파일을 매번 다시 읽지 않는다.
3. 여러 스레드가 함께 불러도 줄이 섞이지 않게 잠근다.
4. 마지막 줄이 쓰다 만 줄이면 버리고, 그 자리부터 정상으로 이어 쓴다.

근거: docs/decisions/0015-run-logs.md · docs/11-api.md 3절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from pydantic import BaseModel

from cue_route.models import to_line


class RunLogError(Exception):
    """기록 파일을 읽지 못했다. 메시지에는 줄 번호만 쓴다."""


class RunLog:
    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._events: list[dict] = []
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            self._path.touch()
            return
        data = self._path.read_bytes()
        cut = data.rfind(b"\n") + 1
        if cut != len(data):  # 쓰다 만 마지막 줄은 지우고 다음 줄부터 이어 쓴다
            with self._path.open("r+b") as f:
                f.truncate(cut)
            data = data[:cut]
        for number, line in enumerate(data.splitlines(), start=1):
            if not line:
                continue
            try:
                self._events.append(json.loads(line))
            except ValueError:
                raise RunLogError(f"기록 파일의 {number}번째 줄을 읽지 못했어요") from None

    def append(self, event: BaseModel) -> None:
        data = to_line(event)
        line = json.dumps(data, ensure_ascii=False).encode("utf-8") + b"\n"
        with self._lock:
            with self._path.open("ab") as f:
                f.write(line)
                f.flush()
            self._events.append(data)

    def read(self, after: int) -> tuple[list[dict], int]:
        """after개를 이미 본 것으로 보고, 그 뒤의 사건과 지금까지의 전체 개수를 돌려준다."""
        with self._lock:
            start = max(after, 0)
            return list(self._events[start:]), len(self._events)
