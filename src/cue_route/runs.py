"""강의 하나를 정리하는 실행을 맡고, 기록에서 상태를 되살린다.

하는 일
1. 한 번에 하나만 정리한다. 뒤에서 돌리고 사건은 result/runs/<번호>/events.jsonl에 쌓는다.
2. 상태를 따로 들고 있지 않고 기록에서 읽는다. 서버를 껐다 켜도 지난 실행이 열린다.
3. 사람이 검토 대기의 범주를 고르면 그 묶음만 다시 정리한다. 같은 묶음을 두 번 받지 않는다.

근거: docs/11-api.md · D-0015 · D-0017

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import json
import logging
import re
import secrets
import threading
import time
from collections import Counter
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from cue_route.graph import handle_group, run_pipeline
from cue_route.models import (
    OUT_OF_SCOPE, REVIEW, AppConfig, Cue, DecisionMade, Group, Lecture, Result, ResultMade, RouteConfig, RunFailed, RunFinished,
    RunStarted, RunSummary, Segment,
)
from cue_route.ports import Handler, HandlerContext, LLMAuthError, LLMClient, Rechecker, Router
from cue_route.report import run_html
from cue_route.runlog import RunLog
from cue_route.usage import Usage, spent

log = logging.getLogger(__name__)
RUN_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")


class Busy(Exception):
    """이미 정리하는 중."""


class NotFound(Exception):
    """없는 실행이나 묶음."""


class BadRoute(Exception):
    """고를 수 없는 범주이거나, 이미 정리가 끝난 묶음."""


@dataclass(frozen=True)
class Engine:
    """실행에 필요한 부품. 라우팅만 확인할 때는 llm과 recheck가 없다."""

    config: AppConfig
    manual_version: str
    router: Router
    handlers: Mapping[str, Handler]
    llm: LLMClient | None = None
    recheck: Rechecker | None = None
    route_only: bool = False
    meters: Mapping[str, Usage] = field(default_factory=dict)  # 단계마다 쓴 토큰


class Runs:
    def __init__(self, folder: Path, engine: Engine) -> None:
        self._folder, self._engine = folder, engine
        self._logs: dict[str, RunLog] = {}
        self._working: Counter[str] = Counter()  # 실행마다 아직 끝나지 않은 일의 수
        self._picking: set[tuple[str, str]] = set()
        self._active = False
        self._summaries: dict[str, tuple[tuple[int, int], RunSummary]] = {}  # 파일이 그대로면 다시 읽지 않는다
        self._lock = threading.Lock()
        self._report_lock = threading.Lock()
        self._pool = ThreadPoolExecutor(4, thread_name_prefix="run")

    def start(self, lecture: Lecture, transcript: str, cues: list[Cue], segments: list[Segment]) -> str:
        """정리를 시작하고 실행 번호를 돌려준다. 이미 하나가 돌고 있으면 Busy."""
        with self._lock:
            if self._active:
                raise Busy
            self._active = True
        try:
            run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
            folder = self._folder / run_id
            folder.mkdir(parents=True)
            (folder / "transcript.txt").write_text(transcript, encoding="utf-8", newline="\n")
            events, e = RunLog(folder / "events.jsonl"), self._engine
            events.append(RunStarted(
                run_id=run_id, lecture=lecture.model_copy(update={"id": run_id}), cues=cues, segments=segments,
                routes=e.config.routes, config_version=e.config.version, manual_version=e.manual_version,
                router=e.router.name, route_only=e.route_only, threshold=e.config.threshold,
                unclear_threshold=e.config.unclear_threshold, joke_threshold=e.config.joke_threshold))
            with self._lock:
                self._logs[run_id] = events
                self._working[run_id] += 1
            self._pool.submit(self._run, run_id, lecture.uploaded_on, segments, events)
            return run_id
        except BaseException:
            with self._lock:
                self._active = False
            raise

    def recent(self, limit: int = 200) -> list[RunSummary]:
        """지난 실행을 새것부터. 읽을 수 없는 기록은 건너뛴다."""
        names = sorted((p.name for p in self._folder.glob("*") if RUN_ID.fullmatch(p.name)), reverse=True)
        found = []
        for run_id in names[:limit]:
            try:
                found.append(self._summary(run_id))
            except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
                log.warning("기록을 읽지 못함: %s", type(error).__name__)
        return found

    def _summary(self, run_id: str) -> RunSummary:
        path = self._folder / run_id / "events.jsonl"
        stat = path.stat()
        mark = (stat.st_mtime_ns, stat.st_size)
        with self._lock:
            working = self._working[run_id] > 0
            known = self._summaries.get(run_id)
        if known and known[0] == mark and not working:
            return known[1]
        lines = path.read_text(encoding="utf-8").splitlines()
        started = json.loads(lines[0])
        results, ended = {}, None
        for line in lines[1:]:
            if '"type": "result"' in line or '"type":"result"' in line:
                result = json.loads(line)["result"]
                results[result["group_id"]] = result["route"] or result["action"]
            elif '"type": "run_f' in line or '"type":"run_f' in line:
                ended = json.loads(line)
        done = ended is not None and ended["type"] == "run_finished"
        lecture = started["lecture"]
        summary = RunSummary(
            run_id=run_id, title=lecture["title"], video_id=lecture["video_id"], uploaded_on=lecture["uploaded_on"],
            started_at=datetime.strptime(run_id[:15], "%Y%m%d-%H%M%S").isoformat(),
            status="done" if done else "running" if working and ended is None else "failed",
            route_only=started["route_only"], router=started["router"], length=max((c["t"] for c in started["cues"]), default=0),
            segments=len(started["segments"]), counts=dict(Counter(results.values())), seconds=ended["seconds"] if done else None)
        with self._lock:
            self._summaries[run_id] = (mark, summary)
        return summary

    def events(self, run_id: str, after: int) -> tuple[list[dict], int, bool]:
        """after 뒤의 사건, 다음에 물을 번호, 더 올 것이 없는지."""
        events = self._open(run_id)
        with self._lock:
            idle = self._working[run_id] == 0  # 사건보다 먼저 봐야 마지막 사건을 놓치지 않는다
        rows, following = events.read(after)
        return rows, following, idle

    def pick(self, run_id: str, group_id: str, route: str) -> None:
        """검토 대기 묶음의 범주를 사람이 고르거나, 실패한 묶음을 다시 정리한다. 결과는 사건으로 온다."""
        events, key = self._open(run_id), (run_id, group_id)
        with self._lock:  # 고를 수 있는지 보는 일과 표시하는 일 사이에 다른 요청이 끼지 못하게 한다
            if key in self._picking:
                raise Busy
            rows, _ = events.read(0)
            started = rows[0]
            latest = {r["result"]["group_id"]: r["result"] for r in rows if r["type"] == "result"}
            if group_id not in latest:
                raise NotFound
            open_again = latest[group_id]["action"] == REVIEW or latest[group_id]["status"] == "failed"
            if (started["route_only"] or self._engine.route_only or not open_again
                    or route not in {OUT_OF_SCOPE, *(r.name for r in self._engine.config.routes)}):
                raise BadRoute
            self._picking.add(key)
            self._working[run_id] += 1
        segments = [Segment.model_validate(s) for s in started["segments"]]
        chosen = [s for s in segments if s.id in latest[group_id]["segment_ids"]]
        uploaded = started["lecture"]["uploaded_on"]
        self._pool.submit(self._picked, key, Group(id=group_id, route=route, segments=chosen), segments,
                          date.fromisoformat(uploaded) if uploaded else None, events)

    def _open(self, run_id: str) -> RunLog:
        if not RUN_ID.fullmatch(run_id):
            raise NotFound
        with self._lock:
            if run_id not in self._logs:
                path = self._folder / run_id / "events.jsonl"
                if not path.is_file():
                    raise NotFound
                events = RunLog(path)
                rows, _ = events.read(0)
                if not rows or rows[0]["type"] != "run_started":
                    raise NotFound
                if not any(r["type"] in ("run_finished", "run_failed") for r in rows):
                    events.append(RunFailed(message="정리가 중간에 멈췄어요. 새 강의로 다시 시작해 주세요"))
                self._logs[run_id] = events
            return self._logs[run_id]

    def _context(self, segments: list[Segment], uploaded_on: date | None):
        def make(route: RouteConfig) -> HandlerContext:
            return HandlerContext(llm=self._engine.llm, segments=segments, uploaded_on=uploaded_on,
                                  today=date.today(), tools=tuple(route.tools))
        return make

    def _run(self, run_id: str, uploaded_on: date | None, segments: list[Segment], events: RunLog) -> None:
        e, started, counts = self._engine, time.monotonic(), Counter()

        broken, before = 0, {k: m.snapshot() for k, m in e.meters.items()}

        def emit(event) -> None:
            nonlocal broken
            if isinstance(event, DecisionMade):
                broken += event.decision.error is not None
            if isinstance(event, ResultMade):
                counts[event.result.route or event.result.action] += 1
            events.append(event)

        try:
            run_pipeline(segments, config=e.config, router=e.router, recheck=e.recheck, handlers=e.handlers,
                         make_context=self._context(segments, uploaded_on), emit=emit, route_only=e.route_only)
            if broken == len(segments):  # 모두 실패했는데 "정리 끝"으로 보이면 안 된다
                events.append(RunFailed(message="대본을 분류하지 못했어요. 인터넷 연결과 모델 사용 한도를 확인해 주세요"))
                return
            events.append(RunFinished(seconds=round(time.monotonic() - started, 1), counts=dict(counts),
                                      usage={k: spent(before[k], m.snapshot()) for k, m in e.meters.items()}))
        except LLMAuthError as error:
            log.warning("실행 실패: %s", type(error).__name__)
            events.append(RunFailed(message="모델에 연결하지 못했어요. .env의 키와 모델 이름을 확인해 주세요"))
        except Exception as error:  # 화면에는 쉬운 말만, 로그에는 종류만
            log.error("실행 실패: %s", type(error).__name__)
            events.append(RunFailed(message="정리하다가 문제가 생겼어요. 다시 시도해 주세요"))
        finally:
            self._write_report(run_id, events)
            with self._lock:
                self._active = False
                self._working[run_id] -= 1

    def _picked(self, key: tuple[str, str], group: Group, segments: list[Segment], uploaded_on: date | None,
                events: RunLog) -> None:
        base = {"group_id": group.id, "segment_ids": [s.id for s in group.segments], "start": group.segments[0].start,
                "picked_by_human": True}
        try:
            if group.route == OUT_OF_SCOPE:
                result = Result(**base, action="OUT_OF_SCOPE", status="skipped")
            else:
                result = handle_group(group, config=self._engine.config, handlers=self._engine.handlers,
                                      make_context=self._context(segments, uploaded_on))
        except Exception as error:
            log.error("고른 묶음 정리 실패: %s", type(error).__name__)
            result = Result(**base, route=group.route, action="HANDLE", status="failed")
        try:
            events.append(ResultMade(result=result))
            self._write_report(key[0], events)
        finally:
            with self._lock:
                self._picking.discard(key)
                self._working[key[0]] -= 1

    def _write_report(self, run_id: str, events: RunLog) -> None:
        try:
            with self._report_lock:
                html = run_html(events.read(0)[0])
                (self._folder / run_id / "report.html").write_text(html, encoding="utf-8", newline="\n")
        except Exception as error:  # 보고서를 못 써도 정리 결과는 남아 있다
            log.error("보고서 쓰기 실패: %s", type(error).__name__)
