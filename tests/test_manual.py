"""매뉴얼 읽기와 지시문 만들기 테스트."""
import re
import tomllib
from pathlib import Path

import pytest

from cue_route.models import AppConfig
from cue_route.routers.manual import instructions, load_manual

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "docs/manual/transcript-manual.md"
CONFIG = AppConfig(**tomllib.loads((ROOT / "config/routes.toml").read_text(encoding="utf-8")))


def test_load_real_manual():
    manual = load_manual(MANUAL)
    assert int(manual.version) >= 2  # 판은 규칙을 고칠 때마다 오른다
    assert {"1.1", "1.6", "2.2", "2.7", "3.6", "4.4", "5.3"} <= set(manual.rules)
    assert "우선순위" in manual.rules["1.6"]
    assert "D-0019" not in manual.rules["2.2"] and "](" not in manual.rules["2.2"]


def test_instructions_drop_reference_column_and_section_6():
    text = instructions(CONFIG, load_manual(MANUAL))
    assert "2.1" in text and "3.4" in text
    for unwanted in ("](", "D-0002", "근거 |", "고치는 법", "PoC-"):
        assert unwanted not in text


def test_without_manual_uses_config_only():
    text = instructions(CONFIG, load_manual(MANUAL), use_manual=False)
    assert "TASK > QNA > CONCEPT" in text
    assert CONFIG.routes[0].description in text
    assert "매뉴얼" not in text and "2.2" not in text


@pytest.mark.parametrize("content", ["", "판 1\n표 없음", "| 1.1 | 뜻 | 근거 |", "<script>\x00" * 50_000],
                         ids=["empty", "no_rules", "no_version", "huge"])
def test_bad_manual(tmp_path, content):
    path = tmp_path / "m.md"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_manual(path)


def test_missing_and_binary_file_hide_path(tmp_path):
    (tmp_path / "bin.md").write_bytes(b"\xff\xfe\x00")
    for name in ("없는 파일.md", "bin.md"):
        with pytest.raises(ValueError) as e:
            load_manual(tmp_path / name)
        assert str(tmp_path) not in str(e.value)


def test_rules_and_decisions_point_at_each_other():
    """규칙의 근거로 적은 결정에 정말 그 규칙이 있고, 그 반대도 맞는지 본다(D-0024)."""
    cited: dict[str, set[str]] = {}
    for line in MANUAL.read_text(encoding="utf-8").split("## 6. 고치는 법")[0].splitlines():
        row = re.match(r"\|\s*(\d\.\d)\s*\|.*\|([^|]*)\|$", line) or re.match(r"\*\*(\d\.\d) .*\((D-\d{4})\)$", line)
        for decision in re.findall(r"D-(\d{4})", row[2]) if row else []:
            cited.setdefault(decision, set()).add(row[1])
    listed = {}
    for path in (ROOT / "docs/decisions").glob("0*.md"):
        found = re.search(r"^- 매뉴얼 규칙: (.+)$", path.read_text(encoding="utf-8"), re.M)
        if found:
            listed[path.name[:4]] = set(re.findall(r"\d\.\d", found[1]))
    assert len(cited) >= 6
    assert cited == listed
