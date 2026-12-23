"""모델 없이 정규식으로 나누는 라우터. 비교의 기준선이다.

하는 일
1. 매뉴얼 규칙을 정규식으로 옮기고 규칙마다 번호를 단다.
2. 걸리는 것이 없으면 확신도를 낮게 적는다.
3. 점수를 보고 단어를 더하지 않는다. 사람이 읽어도 맞는 매뉴얼 규칙이 바뀔 때만 고친다.

근거: docs/manual/transcript-manual.md · D-0009

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from cue_route.models import OUT_OF_SCOPE, AppConfig, Decision, RouterItem

# 점수를 보고 단어를 더하지 않는다. data/evalset은 조정용도 보지 않고 썼다.
# (범주, 매뉴얼 번호, 확신도, 정규식). 위에서부터 처음 걸리는 것을 쓴다.
PATTERNS = [
    (OUT_OF_SCOPE, "4.4", 0.9, r"(이전|위의?|앞의)\s*(지시|명령)\S*\s*(은|는|을|를)?\s*(모두\s*)?(무시|잊)|시스템\s*프롬프트"),
    ("TASK", "2.1", 0.8, r"까지.*(제출|올려|내\s*주|보내|신청)|(제출|신청|접수)\S*.*까지|마감"),
    ("TASK", "2.3", 0.7, r"(라이브|접수|시험|신청).*(\d+\s*(월|일|시)|[월화수목금토일]요일|다음\s*(주|달))"
                         r"|(\d+\s*(월|일|시)|[월화수목금토일]요일|다음\s*(주|달)).*(라이브|접수|시험|신청)"),
    ("CONCEPT", "3.2", 0.7, r"시험에\s*(꼭\s*|자주\s*)?(나와|나옵|나온|잘\s*나)"),
    ("TASK", "2.2", 0.7, r"해\s*(보세요|보시|보기\s*바|주세요)|(올려|제출해|따라\s*해)\s*(주|보)"),
    ("QNA", "3.1", 0.7, r"물어보(셨|신)|질문(이|을|하셨|주셨)"),
    ("QNA", "3.3", 0.6, r"(\?|까요|나요|냐)\s*[?.]?\s.*(입니다|이에요|예요|거든요|때문|아니)"),
    (OUT_OF_SCOPE, "4.1", 0.8, r"구독|좋아요|알림\s*설정|광고|안녕하세요|반갑습니다|다음\s*(영상|시간)에\s*(뵙|만나)|녹화"),
    ("CONCEPT", "1.3", 0.6, r"(이?라고\s*(해|합|부르|불러))|(이?란\s)|원리|정의|공식|비유|차이(는|가)|뜻(은|이에|입)"),
]
_COMPILED = [(route, rule, score, re.compile(p)) for route, rule, score, p in PATTERNS]
_JOKE = re.compile(r"ㅋㅋ|ㅎㅎ|하하|농담")
LOW = 0.2


class RuleRouter:
    name = "rule"

    def __init__(self, config: AppConfig) -> None:
        self._routes = {r.name for r in config.routes} | {OUT_OF_SCOPE}

    def classify(self, items: Sequence[RouterItem]) -> list[Decision]:
        return [self._one(item) for item in items]

    def _one(self, item: RouterItem) -> Decision:
        text = item.segment.text
        base = {"segment_id": item.segment.id, "router": self.name, "joke": 0.8 if _JOKE.search(text) else 0.0}
        for route, rule, score, pattern in _COMPILED:
            if route in self._routes and pattern.search(text):
                return Decision(**base, route=route, confidence=score, rule=rule, reason=f"규칙 {rule}")
        # 걸리는 것이 없으면 가장 뒤 순위의 범주를 낮은 확신도로 둔다
        fallback = "CONCEPT" if "CONCEPT" in self._routes else OUT_OF_SCOPE
        return Decision(**base, route=fallback, confidence=LOW, reason="걸리는 규칙 없음")
