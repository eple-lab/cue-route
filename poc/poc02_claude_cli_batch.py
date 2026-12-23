"""PoC-02: 대본 조각 여러 개를 Claude CLI 한 번에 보내면 얼마나 빨라지는지 본다.

하는 일
1. PoC-01과 같은 조각 12개를 번호를 붙여 한 번에 보낸다.
2. 빠진 번호나 중복 번호가 있으면 실패로 센다.

근거: docs/poc/02-claude-cli-batch.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from poc01_claude_cli_router import CASES, GUIDE, SCHEMA  # noqa: E402

ITEM = {**SCHEMA, "properties": {"id": {"type": "string"}, **SCHEMA["properties"]},
        "required": ["id", *SCHEMA["required"]]}
BATCH = {"type": "object", "properties": {"items": {"type": "array", "items": ITEM}},
         "required": ["items"], "additionalProperties": False}


def main() -> int:
    model, out = sys.argv[1], Path(sys.argv[2])
    body = "\n".join(f'<segment id="{i}">\n{t}\n</segment>' for i, _, t in CASES)
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--json-schema", json.dumps(BATCH),
           "--system-prompt", GUIDE + "\n조각마다 하나씩, 받은 id를 그대로 적어 items로 답한다.", "--tools", "",
           "--no-session-persistence", "--setting-sources", "project", "--disable-slash-commands"]
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="cue-route-poc-") as cwd:
        p = subprocess.run(cmd, input=body, capture_output=True, text=True, encoding="utf-8", cwd=cwd, timeout=100)
    seconds = round(time.time() - started, 1)
    data = json.loads(p.stdout)
    items = (data.get("structured_output") or json.loads(data["result"]))["items"]
    got = {x["id"]: x for x in items}
    complete = len(items) == len(got) == len(CASES) and set(got) == {c[0] for c in CASES}
    summary = {
        "model": model, "seconds": seconds, "complete": complete,
        "correct_clear": sum(got.get(i, {}).get("route") == g for i, g, _ in CASES if g),
        "total_clear": sum(1 for c in CASES if c[1]),
        "ambiguous_below_0.5": sum(got.get(i, {}).get("confidence", 1) < 0.5 for i, g, _ in CASES if not g),
    }
    out.write_text(json.dumps({"summary": summary, "rows": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for i, g, _ in CASES:
        print(i, g, got.get(i, {}).get("route"), got.get(i, {}).get("confidence"))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
