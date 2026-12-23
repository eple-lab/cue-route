"""범주별 처리기 목록. 설정 파일에는 여기 있는 이름만 쓸 수 있다.

하는 일
1. 처리기 이름과 함수를 잇는다.

근거: D-0005 · docs/10-parallel-work.md 6절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from cue_route.handlers import checklist, concept_note, qa_pairs
from cue_route.ports import Handler

HANDLERS: dict[str, Handler] = {
    "checklist": checklist.handle,
    "qa_pairs": qa_pairs.handle,
    "concept_note": concept_note.handle,
}
