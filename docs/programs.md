# 프로그램 목록

| 이름 | 하는 일 | 상태 | 실행 |
| --- | --- | --- | --- |
| `cue-route serve` | 서버와 화면 | 사용 중 | `uv run cue-route serve` (`--route-only`, `--router rule`, `--port 8000`) |
| `web/` | React 강의 화면 | 사용 중 | `web` 폴더에서 `npm install`, `npm run build`. 고치는 중에는 `npm run dev` |
| `scripts/evaluate.py` | 라우팅 채점, HTML 결과 | 사용 중 | `uv run python scripts/evaluate.py --router decisions` (`--no-manual`, `--no-recheck`) |
| `extension/` | 유튜브 대본을 한 번에 담는 크롬 확장 프로그램 | 시험 중 | [설치와 쓰는 법](../extension/README.md). 테스트: `node --test extension/test/*.test.mjs` |
| `cue-route graph` | 지금 설정의 그래프를 Mermaid로 | 사용 중 | `uv run cue-route graph` |
| `scripts/grade.py` | 정리 결과 채점, 채점기 시험 | 사용 중 | `uv run python scripts/grade.py` (`--check-judge`) |
| `scripts/record_demo.py` | 공개 데모에 넣을 결과 녹화 | 사용 중 | `uv run python scripts/record_demo.py` |
| 공개 데모 | 녹화한 결과만 보는 [정적 페이지](https://eple-lab.github.io/cue-route/) | 사용 중 | `web` 폴더에서 `npm run build:demo`. 배포는 `.github/workflows/pages.yml` |
| `scripts/compare_routers.py` | 같은 강의로 라우터의 시간, 토큰, 비용, 결과 비교 | 사용 중 | `uv run python scripts/compare_routers.py <실행 번호>` |
| `scripts/make_evalset2.py` | 2차 평가셋 쓰기와 라벨 | 사용 중 | `uv run python scripts/make_evalset2.py write`, `… label`, `… freeze f001=CONCEPT`, 매뉴얼을 고친 뒤 `… recheck` |
| 테스트 | 모델을 부르지 않는 테스트 | 사용 중 | `uv run pytest`, `web` 폴더에서 `npm test` |
| `poc/poc01_claude_cli_router.py` | 조각을 하나씩 분류 | PoC | `uv run --no-project python -I poc/poc01_claude_cli_router.py sonnet <결과.json>` |
| `poc/poc02_claude_cli_batch.py` | 조각을 묶어 분류 | PoC | `uv run --no-project python poc/poc02_claude_cli_batch.py sonnet <결과.json>` |
| `poc/poc03_player_sync.html` | 영상과 대본 맞추기 | PoC | `poc` 폴더에서 로컬 서버를 켜고 브라우저로 연다 |
| `poc/poc04_transcript_merge.py` | 대본 읽기와 합치기 | PoC | `uv run --no-project python -I poc/poc04_transcript_merge.py` |
| `poc/poc05_dynamic_graph.py` | 설정으로 그래프 만들기 | PoC | `uv run --no-project --with langgraph==1.3.5 python -I poc/poc05_dynamic_graph.py` |
| `poc/poc05_routes.toml` | PoC-05 설정 예시 | PoC | |
| `poc/poc06_decisions_router.py` | Decisions 분류, HTML 결과 | PoC | `uv run --no-project --env-file .env --with openai==3.74.1 python poc/poc06_decisions_router.py detail` |
| `poc/poc07_segment_compare.py` | 자르는 방법 비교, HTML 결과 | PoC | `uv run --no-project --env-file .env --with openai==3.74.1 python poc/poc07_segment_compare.py` |
| `scripts/split_evalset.py` | 평가셋 검사와 나누기 | 사용 중 | `uv run --no-project python -I scripts/split_evalset.py <원본.jsonl> <저장할 폴더>` |

PoC 결과는 [docs/poc](poc/README.md)에 있다. PoC-01과 02는 Claude 사용량을 쓴다. 06과 07은 OpenAI 키를 쓰고 결과를 `result/poc/`에 남긴다. 03은 유튜브에 접속한다. 04와 05는 밖으로 보내는 것이 없다.

로컬 서버: `uv run --no-project python -I -m http.server 8765 --bind 127.0.0.1`
