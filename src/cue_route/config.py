"""범주 설정 파일(TOML)을 읽고 검사한다.

하는 일
1. 범주 수, 이름, 처리기와 도구 이름, 기준값, 모르는 항목을 확인한다.
2. 잘못되면 어느 범주가 문제인지 적은 ConfigError를 낸다. 경로는 적지 않는다.

근거: D-0005 · D-0013 · docs/poc/05-dynamic-graph.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
import tomllib
from collections.abc import Collection
from pathlib import Path

from cue_route.models import RESERVED_ROUTES, AppConfig, RouteConfig

NAME = re.compile(r"[A-Z][A-Z_]{1,30}")
THRESHOLDS = ("threshold", "unclear_threshold", "joke_threshold")


class ConfigError(ValueError):
    pass


def load_config(path: str | Path, handlers: Collection[str], tools: Collection[str]) -> AppConfig:
    try:
        data = tomllib.loads(Path(path).read_text(encoding="utf-8-sig"))
    except OSError:
        raise ConfigError("설정 파일을 읽을 수 없어요") from None
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise ConfigError("설정 파일의 형식이 잘못됐어요") from None

    if set(data) - {"version", "routes", *THRESHOLDS}:
        raise ConfigError("설정 파일에 모르는 항목이 있어요")
    if not isinstance(data.get("version"), str) or not data["version"].strip():
        raise ConfigError("설정의 version이 필요해요")
    for key in THRESHOLDS:
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise ConfigError(f"{key}는 0~1 사이의 수여야 해요")
    routes = data.get("routes")
    if not isinstance(routes, list) or not 1 <= len(routes) <= 10:
        raise ConfigError("범주는 1~10개여야 해요")

    seen: set[str] = set()
    for number, route in enumerate(routes, 1):
        where = f"{number}번째 범주"
        if not isinstance(route, dict):
            raise ConfigError(f"{where}: 형식이 잘못됐어요")
        name = route.get("name")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ConfigError(f"{where}: 이름은 대문자와 밑줄로 2~31자여야 해요")
        where = f"{where}({name})"
        if name in RESERVED_ROUTES:
            raise ConfigError(f"{where}: 예약된 이름은 쓸 수 없어요")
        if name in seen:
            raise ConfigError(f"{where}: 범주 이름이 겹쳐요")
        seen.add(name)
        if set(route) - set(RouteConfig.model_fields):
            raise ConfigError(f"{where}: 모르는 항목이 있어요")
        for key in ("label", "description"):
            if not isinstance(route.get(key), str) or not route[key].strip():
                raise ConfigError(f"{where}: {key}가 비어 있어요")
        if not isinstance(route.get("handler"), str) or route["handler"] not in handlers:
            raise ConfigError(f"{where}: 등록되지 않은 처리기예요")
        names = route.get("tools", [])
        if not isinstance(names, list) or any(not isinstance(t, str) or t not in tools for t in names):
            raise ConfigError(f"{where}: 등록되지 않은 도구가 있어요")
        if not isinstance(route.get("guard_joke", False), bool):
            raise ConfigError(f"{where}: guard_joke는 true나 false여야 해요")
    return AppConfig.model_validate(data)
