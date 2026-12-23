"""화면이 부르는 서버. 이 PC에서만 연다.

하는 일
1. 입력을 검사하고 실행을 시작한다. 정리는 Runs가 한다.
2. 오류는 늘 {code, message}로 주고, message에는 쉬운 말만 넣는다.
3. 허용한 주소에서 온 요청만 받는다. 다른 사이트가 몰래 부르지 못하게 한다.

근거: docs/11-api.md · docs/05-security.md 2절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from cue_route.models import Lecture
from cue_route.runs import BadRoute, Busy, Engine, NotFound, Runs
from cue_route.segment import split_segments
from cue_route.transcript import TranscriptError, VideoUrlError, parse_transcript, parse_video_id

log = logging.getLogger(__name__)
MAX_BODY = 1_000_000  # 대본 20만 자가 UTF-8로 약 60만 바이트
DEV_PORT = 5173  # 화면 개발 서버
DEMO_URL = "https://www.youtube.com/watch?v=n1QoPopxZoM"
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' https://www.youtube.com; style-src 'self' 'unsafe-inline'; "
        "frame-src https://www.youtube.com https://www.youtube-nocookie.com; img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
    "Referrer-Policy": "strict-origin-when-cross-origin",  # 유튜브 플레이어가 주소 정보를 요구한다
    "X-Content-Type-Options": "nosniff",
}


class RunRequest(BaseModel):
    video_url: str = Field(max_length=2000)
    transcript: str
    uploaded_on: str | None = Field(default=None, max_length=20)
    title: str = Field(default="", max_length=200)


class PickRequest(BaseModel):
    route: str = Field(max_length=40)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status, self.code, self.message = status, code, message


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message}, status, headers=HEADERS)


def _date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        found = date.fromisoformat(value)
    except ValueError:
        raise ApiError(400, "bad_date", "영상 올린 날을 확인해 주세요") from None
    if not date(2005, 1, 1) <= found <= date.today():
        raise ApiError(400, "bad_date", "영상 올린 날은 오늘이거나 그 전이어야 해요")
    return found


def create_app(engine: Engine, *, results: Path, demo: Path, web: Path | None = None, port: int = 8000,
               provider: str = "", model: str = "") -> FastAPI:
    app = FastAPI(title="cue-route", docs_url=None, redoc_url=None, openapi_url=None)
    runs, config = Runs(results / "runs", engine), engine.config
    origins = {f"http://{host}:{p}" for host in ("127.0.0.1", "localhost") for p in (port, DEV_PORT)}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin is not None and origin not in origins:
            return _error(403, "forbidden", "허용하지 않은 주소에서 온 요청이에요")
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdigit() or int(size) > MAX_BODY:
                return _error(413, "bad_transcript", "대본이 너무 길어요")
        try:
            response = await call_next(request)
        except Exception as error:
            log.error("요청 실패: %s", type(error).__name__)
            return _error(500, "server_error", "문제가 생겼어요. 잠시 뒤 다시 시도해 주세요")
        response.headers.update(HEADERS)
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.exception_handler(ApiError)
    async def on_api_error(_: Request, error: ApiError) -> JSONResponse:
        return _error(error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def on_invalid(_: Request, __: RequestValidationError) -> JSONResponse:
        return _error(400, "bad_request", "보낸 내용을 확인해 주세요")

    @app.exception_handler(HTTPException)
    async def on_http(_: Request, error: HTTPException) -> JSONResponse:
        return _error(error.status_code, "not_found" if error.status_code == 404 else "bad_request", "없는 주소이거나 쓸 수 없는 방식이에요")

    @app.get("/api/meta")
    def meta() -> dict:
        return {"router": engine.router.name, "provider": provider, "model": model, "route_only": engine.route_only,
                "routes": [r.model_dump() for r in config.routes], "threshold": config.threshold,
                "unclear_threshold": config.unclear_threshold, "joke_threshold": config.joke_threshold}

    @app.get("/api/demo")
    def get_demo() -> dict:
        return {"video_url": DEMO_URL, "title": "예시 대본 (영상의 실제 말과 달라요)", "uploaded_on": "2026-12-16",
                "transcript": demo.read_text(encoding="utf-8")}

    @app.post("/api/runs", status_code=201)
    def start(body: RunRequest) -> dict:
        try:
            video_id = parse_video_id(body.video_url.strip())
        except VideoUrlError as error:
            raise ApiError(400, "bad_url", str(error)) from None
        uploaded_on = _date(body.uploaded_on)
        try:
            cues = parse_transcript(body.transcript)
        except TranscriptError as error:
            raise ApiError(400, "bad_transcript", str(error)) from None
        lecture = Lecture(id="new", title=body.title.strip() or "제목 없는 강의", video_id=video_id, uploaded_on=uploaded_on)
        try:
            return {"run_id": runs.start(lecture, body.transcript, cues, split_segments(cues))}
        except Busy:
            raise ApiError(409, "busy", "다른 강의를 정리하는 중이에요. 끝난 뒤 다시 시작해 주세요") from None

    @app.get("/api/runs")
    def recent() -> dict:
        return {"runs": [r.model_dump(mode="json") for r in runs.recent()]}

    @app.get("/api/runs/{run_id}/events")
    def events(run_id: str, after: int = 0) -> dict:
        try:
            rows, following, done = runs.events(run_id, after)
        except NotFound:
            raise ApiError(404, "not_found", "없는 강의예요") from None
        return {"events": rows, "next": following, "done": done}

    @app.post("/api/runs/{run_id}/groups/{group_id}/route", status_code=202)
    def pick(run_id: str, group_id: str, body: PickRequest) -> dict:
        try:
            runs.pick(run_id, group_id, body.route)
        except NotFound:
            raise ApiError(404, "not_found", "없는 조각이에요") from None
        except BadRoute:
            raise ApiError(400, "bad_route", "이 조각은 그 범주로 보낼 수 없어요") from None
        except Busy:
            raise ApiError(409, "busy", "이 조각을 정리하는 중이에요") from None
        return {}

    if web is not None and web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app
