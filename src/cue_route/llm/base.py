"""모델 연결 셋이 함께 쓰는 도우미.

하는 일
1. 오류를 LLMError / LLMAuthError로 바꾼다. 종류와 상태 코드만 적는다.
2. 답의 형식이 틀리면 한 번만 다시 묻는다.
3. system 앞에 방어 지시문을 붙인다.

근거: docs/05-security.md 3절 · docs/09-models.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from cue_route.ports import LLMAuthError, LLMError
from cue_route.prompts import GUARD

T = TypeVar("T")
AUTH_CODES = (401, 403, 404)
API_TIMEOUT = 60


def guarded(system: str) -> str:
    return f"{GUARD}\n\n{system}"


def status_of(e: BaseException) -> int | None:
    code = getattr(e, "status_code", None) or getattr(e, "code", None)
    return code if isinstance(code, int) else None


def api_error(e: BaseException, label: str, key_name: str) -> LLMError:
    """SDK 오류를 바꾼다. 401/403/404는 다시 해도 안 되는 오류다."""
    code = status_of(e)
    if code in AUTH_CODES:
        return LLMAuthError(f"{label} 인증, 권한 또는 모델 오류 (상태 코드 {code}). {key_name}와 LLM_MODEL을 확인하세요")
    return LLMError(f"{label} 호출 실패 ({type(e).__name__}{f', 상태 코드 {code}' if code else ''})")


def retry_once(attempt: Callable[[], T]) -> T:
    """형식 오류(ValueError)면 한 번만 다시 부른다. pydantic 검증 오류도 ValueError다."""
    for _ in range(2):
        try:
            return attempt()
        except ValueError as e:
            kind = type(e).__name__
    raise LLMError(f"답의 형식이 맞지 않아요 ({kind})")
