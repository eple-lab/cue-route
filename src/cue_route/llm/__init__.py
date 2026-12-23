"""제공자 이름으로 모델 연결을 만든다.

하는 일
1. claude_cli, openai, google 셋. 모르는 이름은 LLMAuthError.

근거: docs/09-models.md 2절 · docs/10-parallel-work.md 6절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from cue_route.llm.claude_cli import ClaudeCliClient
from cue_route.llm.google_api import GoogleClient
from cue_route.llm.openai_api import OpenAIClient
from cue_route.ports import LLMAuthError, LLMClient

PROVIDERS = {
    "claude_cli": (ClaudeCliClient, "claude-sonnet-5-6"),
    "openai": (OpenAIClient, "gpt-6.2-sol"),
    "google": (GoogleClient, "gemini-helium"),
}


def make_llm(provider: str, model: str | None = None) -> LLMClient:
    if provider not in PROVIDERS:
        raise LLMAuthError("모르는 모델 제공자예요. LLM_PROVIDER를 확인하세요")
    client, default = PROVIDERS[provider]
    return client(model or default)
