"""실행 명령: 잘못된 시작을 쉬운 말로 알려 준다."""
import socket
import sys

import pytest

from cue_route import cli


def test_port_in_use(monkeypatch, capsys):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        monkeypatch.setattr(sys, "argv", ["cue-route", "serve", "--port", str(port)])
        assert cli.main() == 2
    assert "--port" in capsys.readouterr().out


def test_unknown_router_in_env(monkeypatch):
    monkeypatch.setenv("ROUTER", "nope")
    monkeypatch.setattr(sys, "argv", ["cue-route", "serve"])
    with pytest.raises(SystemExit):
        cli.main()


def test_rule_route_only_needs_no_model(monkeypatch):
    for name in ("OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    engine = cli.build_engine(router="rule", provider="openai", model=None, route_only=True)
    assert engine.llm is None and engine.recheck is None


def test_graph_shows_every_route(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["cue-route", "graph"])
    assert cli.main() == 0
    out = capsys.readouterr().out
    for name in ("check_handoff", "read_again", "TASK", "QNA", "CONCEPT", "REVIEW", "OUT_OF_SCOPE"):
        assert name in out
