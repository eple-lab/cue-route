"""토큰 세기."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from cue_route.usage import Usage, from_openai, spent


def test_adds_from_many_threads():
    usage = Usage()
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: usage.add(input=2, output=1, cost_usd=0.5), range(200)))
    assert usage.snapshot() == {"calls": 200, "input": 400, "cache_write": 0, "cache_read": 0, "output": 200, "cost_usd": 100}


def test_strange_values_count_as_zero():
    usage = Usage()
    before = usage.snapshot()
    usage.add(input=None, output="많음", cache_read=True, cost_usd=-1)
    assert spent(before, usage.snapshot()) == {"calls": 1, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "cost_usd": 0}


def test_openai_cached_part_is_split():
    usage = SimpleNamespace(input_tokens=100, output_tokens=7, input_tokens_details=SimpleNamespace(cached_tokens=60))
    assert from_openai(usage) == {"input": 40, "cache_read": 60, "output": 7}
    assert from_openai(None) == {"input": None, "cache_read": 0, "output": None}
