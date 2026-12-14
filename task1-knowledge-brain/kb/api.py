"""HTTP API and chat screen. Interactive documentation is at /docs."""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import config
from .answer import Answer, answer_question, escalate, resolve
from .crawler import crawl
from .llm import LLM
from .store import Store

log = logging.getLogger("kb.api")
store = Store()
llm = LLM()
crawl_lock = asyncio.Lock()


async def run_crawl(limit: int | None = None) -> None:
    if crawl_lock.locked():
        return
    async with crawl_lock:
        try:
            log.info("crawl finished: %s", await crawl(limit))
        except Exception:
            log.exception("crawl failed")


async def daily_loop() -> None:
    while True:
        last = store.query("SELECT max(finished_at) AS at FROM runs")[0]["at"]
        if not last or datetime.now(timezone.utc) - datetime.fromisoformat(last) > timedelta(days=1):
            await run_crawl()
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(daily_loop()) if config.DAILY_CRAWL else None
    yield
    if task:
        task.cancel()


def check_key(x_api_key: str = Header(default="")) -> None:
    if config.API_KEY and x_api_key != config.API_KEY:
        raise HTTPException(401, "Missing or wrong X-API-Key header")


app = FastAPI(title="Knowledge Brain", version="1.0", lifespan=lifespan)
protected = [Depends(check_key)]


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    create_escalation: bool = True


class ExpertAnswer(BaseModel):
    answer: str = Field(min_length=3, max_length=8000)


class NewEscalation(BaseModel):
    question: str = Field(min_length=3)
    reason: str = "Raised by a client application"


@app.get("/")
def chat_page() -> FileResponse:
    return FileResponse(config.ROOT / "static" / "chat.html")


@app.get("/health")
def health() -> dict[str, Any]:
    counts = store.query("SELECT (SELECT count(*) FROM pages WHERE status='done') AS pages, "
                         "(SELECT count(*) FROM chunks) AS chunks")[0]
    return {"ok": True, **counts}


@app.post("/query", response_model=Answer, dependencies=protected)
async def query(body: Question) -> Answer:
    try:
        return await answer_question(store, llm, body.question,
                                     create_escalation=body.create_escalation)
    except Exception as error:
        log.exception("query failed")
        raise HTTPException(503, f"Could not answer right now ({type(error).__name__})") from error


@app.post("/ingestion/run", status_code=202, dependencies=protected)
def start_ingestion(tasks: BackgroundTasks, limit: int | None = None) -> dict[str, str]:
    if crawl_lock.locked():
        raise HTTPException(409, "A crawl is already running")
    tasks.add_task(run_crawl, limit)
    return {"status": "started"}


@app.get("/ingestion/status", dependencies=protected)
def ingestion_status() -> dict[str, Any]:
    return {"running": crawl_lock.locked(),
            "pages": store.query("SELECT status, count(*) AS count FROM pages GROUP BY status"),
            "runs": store.query("SELECT * FROM runs ORDER BY id DESC LIMIT 5")}


@app.get("/escalations", dependencies=protected)
def list_escalations(status: str = "open") -> list[dict[str, Any]]:
    return store.query("SELECT * FROM escalations WHERE status=? ORDER BY id DESC", (status,))


@app.post("/escalations", status_code=201, dependencies=protected)
def create_task(body: NewEscalation) -> dict[str, int]:
    return {"id": escalate(store, body.question, body.reason)}


@app.post("/escalations/{escalation_id}/resolve", dependencies=protected)
def resolve_task(escalation_id: int, body: ExpertAnswer) -> dict[str, str]:
    if not resolve(store, escalation_id, body.answer):
        raise HTTPException(404, "No such escalation")
    return {"status": "resolved"}
