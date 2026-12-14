"""Retrieve evidence, ask Claude, verify citations, escalate when unsure."""
from typing import Literal

from pydantic import BaseModel

from . import config
from .llm import LLM
from .store import Store, now


class Draft(BaseModel):
    answered: bool
    answer: str
    reason: str
    used_sources: list[int]


class Source(BaseModel):
    title: str
    url: str
    image_url: str | None = None


class Answer(BaseModel):
    status: Literal["answered", "insufficient_evidence"]
    answer: str
    sources: list[Source]
    escalation_id: int | None = None
    model: str


def prompt(version: str = "answer_v1") -> str:
    return (config.ROOT / "prompts" / f"{version}.txt").read_text(encoding="utf-8")


def escalate(store: Store, question: str, reason: str) -> int:
    """Create a task for a human, without duplicating an open one."""
    open_task = store.query(
        "SELECT id FROM escalations WHERE status='open' AND lower(question)=lower(?)", (question,))
    if open_task:
        return open_task[0]["id"]
    return store.execute("INSERT INTO escalations(question,reason,created_at) VALUES(?,?,?)",
                         (question, reason, now()))


async def answer_question(store: Store, llm: LLM, question: str, model: str | None = None,
                          create_escalation: bool = True) -> Answer:
    model = model or config.ANSWER_MODEL
    hits = store.search(question)
    reason = "Nothing related was found in the help center."
    if hits:
        context = "\n\n".join(f'<source id="{n}" title="{h["title"]}">\n{h["text"]}\n</source>'
                              for n, h in enumerate(hits, 1))
        draft = await llm.structured(model, prompt(), f"{context}\n\nQuestion: {question}", Draft)
        used = [hits[n - 1] for n in dict.fromkeys(draft.used_sources) if 0 < n <= len(hits)]
        # An answer with no valid citation is not trusted.
        if draft.answered and used:
            unique: dict[tuple[str, str | None], Source] = {}
            for hit in used:
                unique[(hit["url"], hit["image_url"])] = Source(
                    title=hit["title"], url=hit["url"], image_url=hit["image_url"])
            return Answer(status="answered", answer=draft.answer,
                          sources=list(unique.values()), model=model)
        reason = draft.reason or "The answer had no supporting source."
    ticket = escalate(store, question, reason) if create_escalation else None
    return Answer(status="insufficient_evidence",
                  answer="I don't know this from the help center. A human expert needs to answer.",
                  sources=[], escalation_id=ticket, model=model)


def resolve(store: Store, escalation_id: int, expert_answer: str) -> bool:
    """Save the expert's answer and make it searchable."""
    rows = store.query("SELECT * FROM escalations WHERE id=?", (escalation_id,))
    if not rows:
        return False
    store.execute("UPDATE escalations SET status='resolved', answer=?, resolved_at=? WHERE id=?",
                  (expert_answer, now(), escalation_id))
    question = rows[0]["question"]
    store.replace_chunks(f"expert://{escalation_id}", f"Expert answer: {question}",
                         [(f"Question: {question}\nApproved answer: {expert_answer}", None)])
    return True
