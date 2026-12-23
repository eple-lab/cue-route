"""검토 대기로 보내기 직전에 앞뒤를 보고 한 번 더 읽는다.

하는 일
1. 앞뒤 두 조각씩을 함께 보여 주고 범주, 정할 수 없음, 농담, 이유를 받는다.
2. 정할 수 없으면 unclear=1.0. 실패하면 error를 채운다. 인증 오류만 올린다.

근거: D-0012 · docs/manual/transcript-manual.md 5절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import ConfigDict, create_model

from cue_route.models import AppConfig, Decision, Ratio, RouterItem, Segment
from cue_route.ports import LLMAuthError, LLMClient, LLMError, Rechecker
from cue_route.prompts import wrap_segment
from cue_route.routers.llm_router import route_names
from cue_route.routers.manual import Manual, instructions

AROUND = 2
ASK = """
[한 번 더 읽기]
처음 판단이 애매했던 조각이다. 앞뒤 조각을 함께 보고 role="target" 조각 하나만 판단한다.
- route: 고른 범주
- cannot_tell: 앞뒤를 봐도 뜻이나 범주를 정할 수 없으면 true
- joke: 0~1. 말하는 사람이 농담이나 과장된 말투인 정도
- reason: 짧은 한 문장"""


def make_rechecker(llm: LLMClient, *, config: AppConfig, manual: Manual) -> Rechecker:
    schema = create_model("Recheck", __config__=ConfigDict(extra="forbid"), route=(Literal[route_names(config)], ...),
                          cannot_tell=(bool, ...), joke=(Ratio, ...), reason=(str, ...))
    system = instructions(config, manual).replace(
        "글에는 [앞], [판단할 조각], [뒤]가 있다. [판단할 조각]만 분류하고 [앞]과 [뒤]는 뜻을 이해하는 데만 쓴다.",
        "조각이 시간 순서로 여러 개 온다.") + "\n" + ASK

    def recheck(item: RouterItem, around: Sequence[Segment], first: Decision) -> Decision:
        base = {"segment_id": item.segment.id, "router": first.router}
        try:
            answer = llm.structured(system, _window(item, around), schema)
        except LLMAuthError:
            raise
        except Exception as e:
            return Decision(**base, error="llm_error" if isinstance(e, LLMError) else type(e).__name__)
        # 다시 읽기는 확신도를 묻지 않는다. 정했으면 1, 못 정했으면 0
        sure = not answer.cannot_tell
        return Decision(**base, model=getattr(llm, "answered_model", None) or llm.model, route=answer.route,
                        confidence=1.0 if sure else 0.0, unclear=0.0 if sure else 1.0, joke=answer.joke,
                        reason=answer.reason)

    return recheck


def _window(item: RouterItem, around: Sequence[Segment]) -> str:
    """around가 대본 전체든 이웃만이든 대상 앞뒤 두 조각씩을 고른다. 없으면 item의 앞뒤 글을 쓴다."""
    target = item.segment
    others = [s for s in around if s.id != target.id]
    if others:
        key = lambda s: (s.start, s.id)  # noqa: E731
        before = [s.text for s in sorted(others, key=key) if key(s) < key(target)][-AROUND:]
        after = [s.text for s in sorted(others, key=key) if key(s) > key(target)][:AROUND]
    else:
        before, after = [t for t in [item.prev_text] if t], [t for t in [item.next_text] if t]
    blocks = [wrap_segment(t, role="before") for t in before]
    blocks.append(wrap_segment(target.text, role="target"))
    blocks += [wrap_segment(t, role="after") for t in after]
    return "\n".join(blocks)
