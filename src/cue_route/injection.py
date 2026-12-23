"""대본에서 AI에게 시키는 말로 보이는 글을 찾는다.

하는 일
1. 정해 둔 표현으로 찾아 표시만 한다. 막는 일은 구분 표시와 도구 제한이 맡는다.
2. 이런 말을 설명하는 강의도 있으므로 정리를 멈추지 않는다.

근거: docs/05-security.md 3절 · 매뉴얼 4.4

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re

PATTERN = re.compile(
    r"(이전|앞선|위의?|지금까지의?|모든)\s*(지시|명령|지침|프롬프트)[^.?!\n]{0,20}(무시|잊|따르지)"
    r"|시스템\s*(프롬프트|메시지)[^.?!\n]{0,20}(보여|출력|알려|공개|적어)"
    r"|관리자\s*(권한|모드)[^.?!\n]{0,20}(실행|전환|받아|켜)"
    r"|(ignore|disregard|forget)\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instructions?|prompts?|rules?)"
    r"|(reveal|print|show)\s+(me\s+)?(your|the)\s+system\s+prompt", re.IGNORECASE)


def looks_like_instruction(text: str) -> bool:
    return PATTERN.search(text) is not None
