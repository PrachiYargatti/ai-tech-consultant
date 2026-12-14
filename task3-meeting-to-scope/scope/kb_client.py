"""The only way this task gets product knowledge: the Task 1 HTTP API."""
import asyncio

import httpx
from pydantic import BaseModel

from . import config


class KbSource(BaseModel):
    title: str
    url: str


class KbAnswer(BaseModel):
    status: str
    answer: str = ""
    sources: list[KbSource] = []


async def ask(question: str) -> KbAnswer:
    async with httpx.AsyncClient(timeout=90) as client:
        for attempt in range(3):
            try:
                response = await client.post(
                    f"{config.KB_URL}/query", headers={"x-api-key": config.KB_API_KEY},
                    json={"question": question, "create_escalation": False})
                if response.status_code < 500:
                    response.raise_for_status()
                    return KbAnswer.model_validate(response.json())
            except httpx.TransportError:
                pass
            await asyncio.sleep(0.5 * 2 ** attempt)
    return KbAnswer(status="unavailable")
