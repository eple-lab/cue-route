"""모델을 몇 번 불렀고 토큰을 얼마나 썼는지 센다.

하는 일
1. 모델 연결마다 하나씩 두고 호출이 끝날 때 더한다. 여러 스레드에서 안전하다.
2. 돈은 계산하지 않는다. CLI가 알려 준 금액만 함께 둔다. 단가는 바뀌므로 비교하는 쪽이 곱한다.

근거: docs/12-evaluation-log.md 8절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import threading
from typing import Any

FIELDS = ("calls", "input", "cache_write", "cache_read", "output", "cost_usd")


class Usage:
    def __init__(self) -> None:
        self._total = dict.fromkeys(FIELDS, 0)
        self._lock = threading.Lock()

    def add(self, **values: Any) -> None:
        """모르거나 숫자가 아닌 값은 0으로 본다. 사용량을 못 읽어도 정리는 계속한다."""
        with self._lock:
            self._total["calls"] += 1
            for name in FIELDS[1:]:
                value = values.get(name)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
                    self._total[name] += value

    def snapshot(self) -> dict[str, float]:
        with self._lock:
            return dict(self._total)


def spent(before: dict[str, float], after: dict[str, float]) -> dict[str, float]:
    return {name: round(after[name] - before[name], 6) for name in FIELDS}


def from_openai(usage: Any) -> dict[str, Any]:
    """OpenAI의 input_tokens에는 캐시에서 읽은 것이 들어 있어 나눈다."""
    details = getattr(usage, "input_tokens_details", None)
    cached = getattr(details, "cached_tokens", None)
    cached = cached if isinstance(cached, int) else 0
    total = getattr(usage, "input_tokens", None)
    return {"input": total - cached if isinstance(total, int) else None, "cache_read": cached,
            "output": getattr(usage, "output_tokens", None)}
