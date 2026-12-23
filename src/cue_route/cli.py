"""실행 명령. cue-route serve [--route-only] [--router 이름] [--port 번호]

하는 일
1. .env와 옵션을 읽어 부품을 고른다. 우선순위는 옵션 > .env > 기본값.
2. --route-only면 정리하는 LLM과 한 번 더 읽기를 만들지 않는다.
3. 늘 127.0.0.1에서만 연다.

근거: D-0017 · docs/09-models.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
from pathlib import Path

from dotenv import load_dotenv

from cue_route.config import ConfigError, load_config
from cue_route.graph import build_gate_graph, build_handle_graph
from cue_route.handlers import HANDLERS
from cue_route.llm import make_llm
from cue_route.ports import LLMAuthError, LLMClient
from cue_route.routers import make_rechecker, make_router
from cue_route.routers.manual import load_manual
from cue_route.runs import Engine
from cue_route.tools import TOOLS

ROOT = Path(__file__).resolve().parents[2]
ROUTERS = ("decisions", "claude_cli", "rule")


def router_llm(provider: str, model: str | None) -> LLMClient:
    """claude_cli 라우터가 쓰는 모델. ROUTER_MODEL이 먼저다. 분류는 정리보다 싸고 빠른 모델로 할 수 있다."""
    return make_llm("claude_cli", os.environ.get("ROUTER_MODEL") or (model if provider == "claude_cli" else None))


def build_engine(*, router: str, provider: str, model: str | None, route_only: bool, use_manual: bool = True) -> Engine:
    config = load_config(ROOT / "config/routes.toml", HANDLERS, TOOLS)
    manual = load_manual(ROOT / "docs/manual/transcript-manual.md")
    llm = None if route_only else make_llm(provider, model)
    checker = None if route_only else make_llm(provider, model)  # 사용량을 따로 세려고 정리하는 것과 나눈다
    sorter = router_llm(provider, model) if router == "claude_cli" else None
    chosen = make_router(router, config=config, manual=manual, use_manual=use_manual, llm=sorter)
    meters = {"분류": sorter or chosen, "다시 읽기": checker, "정리": llm}
    return Engine(
        config=config, manual_version=manual.version, handlers=HANDLERS, llm=llm, route_only=route_only,
        router=chosen, recheck=make_rechecker(checker, config=config, manual=manual) if checker else None,
        meters={k: v.usage for k, v in meters.items() if hasattr(v, "usage")})


def draw_graphs() -> str:
    """설정에서 실제로 만들어진 두 그래프. 범주를 더하면 그림도 바뀐다."""
    config = load_config(ROOT / "config/routes.toml", HANDLERS, TOOLS)
    never = lambda *_: None  # noqa: E731  그림만 그리므로 불리지 않는다
    parts = (("넘길지 정하기", build_gate_graph(config, never)), ("범주별로 정리하기", build_handle_graph(config, HANDLERS, never)))
    return "\n".join(f"%% {name}\n{g.get_graph().draw_mermaid(with_styles=False)}" for name, g in parts)


def port_in_use(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    # LangGraph가 대본을 추적 서비스로 보내지 않게 한다. PC에 켜져 있어도 끈다
    os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    parser = argparse.ArgumentParser(prog="cue-route")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("graph", help="지금 설정으로 만들어지는 그래프를 Mermaid로 보여 준다")
    serve = commands.add_parser("serve", help="화면과 서버를 켠다")
    serve.add_argument("--route-only", action="store_true", help="라우팅만 확인한다. 정리하는 LLM을 부르지 않는다")
    serve.add_argument("--router", choices=ROUTERS, default=os.environ.get("ROUTER") or "decisions")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.command == "graph":
        print(draw_graphs())
        return 0
    if args.router not in ROUTERS:  # 기본값(.env)은 argparse가 검사하지 않는다
        parser.error(f"ROUTER는 {', '.join(ROUTERS)} 중 하나여야 해요")
    if port_in_use(args.port):
        print(f"{args.port}번 포트를 이미 쓰고 있어요. 켜 둔 cue-route를 끄거나 --port로 다른 번호를 주세요")
        return 2
    provider, model = os.environ.get("LLM_PROVIDER") or "claude_cli", os.environ.get("LLM_MODEL") or None
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    try:
        engine = build_engine(router=args.router, provider=provider, model=model, route_only=args.route_only)
    except (ConfigError, LLMAuthError) as error:
        print(f"켤 수 없어요: {error}")
        return 2

    import uvicorn

    from cue_route.server import create_app

    web = ROOT / "web/dist"
    if not web.is_dir():
        print("화면이 아직 없어요. web 폴더에서 npm install, npm run build를 먼저 해 주세요")
    used = "부르지 않음" if engine.llm is None else f"{engine.llm.provider} / {engine.llm.model}"
    print(f"라우터: {engine.router.name} · 정리하는 모델: {used}\n주소: http://127.0.0.1:{args.port}")
    app = create_app(engine, results=ROOT / "result", demo=ROOT / "data/demo/transcript.txt", web=web, port=args.port,
                     provider=engine.llm.provider if engine.llm else "", model=engine.llm.model if engine.llm else "")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
