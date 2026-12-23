# PoC 모음

만들기 전에 "정말 되는지"를 작게 확인한 기록이다. 모두 2026-12-23에 실행했다.

| PoC | 물음 | 결과 | 코드 |
| --- | --- | --- | --- |
| [01](01-claude-cli-router.md) | Claude CLI로 조각을 분류할 수 있나 | 된다. 하나씩은 느리다 | `poc/poc01_claude_cli_router.py` |
| [02](02-claude-cli-batch.md) | 묶어 보내면 빨라지나 | 12개에 11~15초 | `poc/poc02_claude_cli_batch.py` |
| [03](03-player-sync.md) | 유튜브와 대본을 맞출 수 있나 | 된다 | `poc/poc03_player_sync.html` |
| [04](04-transcript-merge.md) | 끊긴 대본을 합칠 수 있나 | 된다. 11개 확인 통과 | `poc/poc04_transcript_merge.py` |
| [05](05-dynamic-graph.md) | 설정만으로 범주를 늘릴 수 있나 | 된다. 10개 확인 통과 | `poc/poc05_dynamic_graph.py` |
| [06](06-decisions-router.md) | Decisions API가 한국어 조각을 잘 나누나 | 빠르다. 질의응답은 기준을 자세히 적어야 한다 | `poc/poc06_decisions_router.py` |
| [07](07-segment-compare.md) | 자르는 방법이 얼마나 중요한가 | 맞은 줄 30 → 39 (44줄) | `poc/poc07_segment_compare.py` |

PoC 문장은 모두 지어낸 것이고, 평가셋에 넣지 않는다. `poc/results/`에는 범주, 확신도, 시간만 두고 모델이 쓴 이유 글은 뺐다.
