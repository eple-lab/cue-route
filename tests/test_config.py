"""설정 검사."""
from pathlib import Path

import pytest

from cue_route.config import ConfigError, load_config

HANDLERS = {"checklist", "qa_pairs", "concept_note"}
TOOLS = {"resolve_date", "get_context", "search_transcript"}
HEAD = 'version = "1"\nthreshold = 0.5\nunclear_threshold = 0.5\njoke_threshold = 0.5\n'
ROUTE = '[[routes]]\nname = "TASK"\nlabel = "할 일"\ndescription = "설명"\nhandler = "checklist"\n'


def load(tmp_path, text):
    path = tmp_path / "routes.toml"
    path.write_text(text, encoding="utf-8")
    return load_config(path, HANDLERS, TOOLS)


def test_repo_config():
    config = load_config(Path(__file__).resolve().parents[1] / "config/routes.toml", HANDLERS, TOOLS)
    assert [r.name for r in config.routes] == ["TASK", "QNA", "CONCEPT"]


@pytest.mark.parametrize("text", [
    "", "이건 TOML이 아니에요 [", HEAD, HEAD + "routes = []", HEAD + "routes = [1]",
    HEAD + "".join(ROUTE.replace("TASK", "R" + c) for c in "ABCDEFGHIJK"),
    HEAD.replace("threshold = 0.5", "threshold = 1.5", 1) + ROUTE,
    HEAD.replace("joke_threshold = 0.5", "joke_threshold = true") + ROUTE,
    HEAD.replace("unclear_threshold = 0.5", 'unclear_threshold = "0.5"') + ROUTE,
    HEAD.replace('version = "1"', "") + ROUTE,
    "extra = 1\n" + HEAD + ROUTE,
])
def test_bad_file(tmp_path, text):
    with pytest.raises(ConfigError):
        load(tmp_path, text)


@pytest.mark.parametrize("old,new", [
    ('"TASK"', '"task"'), ('"TASK"', '"T"'), ('"TASK"', '"' + "A" * 32 + '"'), ('"TASK"', '"REVIEW"'),
    ('"TASK"', '"OUT_OF_SCOPE"'), ('"할 일"', '"  "'), ('"설명"', '""'), ('"checklist"', '"os.system"'),
    ('"checklist"', "[1]"), ('name', 'nmae'),
    ('handler', 'tools = ["shell"]\nhandler'), ('handler', 'tools = "get_context"\nhandler'),
    ('handler', 'guard_joke = 1\nhandler'), ('handler', 'prompt = "x"\nhandler'),
])
def test_bad_route(tmp_path, old, new):
    with pytest.raises(ConfigError) as error:
        load(tmp_path, HEAD + ROUTE.replace(old, new))
    assert "1번째 범주" in str(error.value)


def test_duplicate_names_the_route(tmp_path):
    with pytest.raises(ConfigError, match=r"2번째 범주\(TASK\)"):
        load(tmp_path, HEAD + ROUTE + ROUTE)


def test_unreadable_hides_path(tmp_path):
    (tmp_path / "bin").write_bytes(b"\xff\xfe\x00")
    for path in (tmp_path / "none.toml", tmp_path, tmp_path / "bin"):
        with pytest.raises(ConfigError) as error:
            load_config(path, HANDLERS, TOOLS)
        assert str(tmp_path) not in str(error.value)
