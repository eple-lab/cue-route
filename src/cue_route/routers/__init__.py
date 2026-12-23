"""이름으로 라우터를 만든다.

하는 일
1. rule, claude_cli, decisions 셋.

근거: docs/10-parallel-work.md 6절 · D-0009

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from cue_route.llm import make_llm
from cue_route.models import AppConfig
from cue_route.ports import LLMClient, Router
from cue_route.routers.decisions import DecisionsRouter
from cue_route.routers.llm_router import LLMRouter
from cue_route.routers.manual import Manual
from cue_route.routers.recheck import make_rechecker
from cue_route.routers.rule import RuleRouter

__all__ = ["make_rechecker", "make_router"]


def make_router(name: str, *, config: AppConfig, manual: Manual, llm: LLMClient | None = None,
                use_manual: bool = True) -> Router:
    if name == "rule":
        return RuleRouter(config)
    if name == "claude_cli":
        return LLMRouter(llm or make_llm("claude_cli"), config, manual, use_manual)
    if name == "decisions":
        return DecisionsRouter(config, manual, use_manual)
    raise ValueError("모르는 라우터예요. ROUTER를 확인하세요")
