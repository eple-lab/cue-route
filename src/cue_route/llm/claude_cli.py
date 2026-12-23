"""claude CLI(claude -p)로 형식이 정해진 답을 받는다.

하는 일
1. 도구를 모두 끄고 빈 임시 폴더에서 부른다. 사용자 글은 stdin으로 준다. 셸을 거치지 않는다.
2. 윈도우 명령줄 길이를 넘으면 부르지 않는다.
3. 결과의 modelUsage에서 실제로 답한 모델 이름을 꺼낸다.

근거: docs/poc/01-claude-cli-router.md · docs/09-models.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from cue_route.llm.base import AUTH_CODES, guarded, retry_once
from cue_route.ports import LLMAuthError, LLMError, T
from cue_route.usage import Usage

TIMEOUT = 180
MAX_COMMAND = 32_000  # 윈도우 명령줄 제한


def _find_cli() -> str:
    path = shutil.which("claude.exe") or shutil.which("claude")
    # .cmd는 셸(cmd.exe)을 거치고 줄바꿈이 든 인자를 자른다
    if not path or path.lower().endswith((".cmd", ".bat")):
        raise LLMAuthError("claude 실행 파일을 찾을 수 없어요")
    return path


class ClaudeCliClient:
    provider = "claude_cli"

    def __init__(self, model: str, executable: str | None = None, runner: Callable[..., Any] = subprocess.run,
                 timeout: int = TIMEOUT) -> None:
        self.model = model
        self.answered_model: str | None = None  # 문자열 하나를 바꿔 넣기만 해서 여러 스레드에서 안전하다
        self.usage = Usage()
        self._exe = executable or _find_cli()
        self._run = runner
        self._timeout = timeout

    def structured(self, system: str, user: str, schema: type[T]) -> T:
        cmd = [self._exe, "-p", "--model", self.model, "--output-format", "json",
               "--json-schema", json.dumps(schema.model_json_schema(), ensure_ascii=False),
               "--system-prompt", guarded(system), "--tools", "", "--no-session-persistence",
               "--setting-sources", "project", "--disable-slash-commands"]
        if len(subprocess.list2cmdline(cmd)) > MAX_COMMAND:
            raise LLMError("claude CLI에 넘길 지시문이 너무 길어요")
        return retry_once(lambda: self._once(cmd, user, schema))

    def _once(self, cmd: list[str], user: str, schema: type[BaseModel]) -> Any:
        with tempfile.TemporaryDirectory(prefix="cue-route-cli-") as cwd:
            try:
                # stderr의 모델 이름 경고는 정상이라 보지 않는다
                proc = self._run(cmd, input=user, capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", cwd=cwd, timeout=self._timeout)
            except subprocess.TimeoutExpired:
                raise LLMError("claude CLI 시간 초과") from None
            except OSError as e:
                raise LLMError(f"claude CLI를 실행할 수 없어요 ({type(e).__name__})") from None
        try:
            data = json.loads(proc.stdout or "")
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("api_error_status") in AUTH_CODES:
            raise LLMAuthError(f"claude CLI 인증 또는 모델 오류 (상태 코드 {data['api_error_status']})")
        if proc.returncode != 0:
            raise LLMError(f"claude CLI 오류 (종료 코드 {proc.returncode})")
        if not isinstance(data, dict):
            raise ValueError("JSON이 아니에요")
        if data.get("is_error"):
            raise LLMError("claude CLI 오류")
        self._remember_model(data.get("modelUsage"))
        used = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        self.usage.add(input=used.get("input_tokens"), cache_write=used.get("cache_creation_input_tokens"),
                       cache_read=used.get("cache_read_input_tokens"), output=used.get("output_tokens"),
                       cost_usd=data.get("total_cost_usd"))
        payload = data.get("structured_output")
        if payload is not None:
            return schema.model_validate(payload)
        result = data.get("result")
        if not isinstance(result, str):
            raise ValueError("구조화된 값이 없어요")
        return schema.model_validate_json(result)

    def _remember_model(self, usage: Any) -> None:
        """modelUsage에는 CLI가 곁일에 쓴 모델도 들어올 수 있다. 부탁한 이름, 없으면 답을 가장 많이 쓴 모델."""
        if not isinstance(usage, dict) or not usage:
            return
        def output(name: str) -> int:
            value = usage[name].get("outputTokens") if isinstance(usage[name], dict) else None
            return value if isinstance(value, int) else 0
        matched = [n for n in usage if n.startswith(self.model)]
        self.answered_model = matched[0] if matched else max(usage, key=output)
