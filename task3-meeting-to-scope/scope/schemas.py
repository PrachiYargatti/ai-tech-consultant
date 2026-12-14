"""The typed handoffs between agents."""
from typing import Literal

from pydantic import BaseModel

Feasibility = Literal["existing_setting", "partial", "custom_work", "needs_clarification"]
Change = Literal["unchanged", "modified", "added", "removed"]


class Extracted(BaseModel):
    description: str
    quote: str
    certainty: Literal["confirmed", "unclear"]
    priority: Literal["must", "should", "could"]


class Extraction(BaseModel):
    requirements: list[Extracted]
    constraints: list[str]
    open_questions: list[str]


class Verdict(BaseModel):
    feasibility: Feasibility
    explanation: str
    acceptance_criteria: list[str]
    questions_for_client: list[str]


class WorkItem(BaseModel):
    task: str
    low_hours: float
    likely_hours: float
    high_hours: float
    assumption: str


class Estimate(BaseModel):
    tasks: list[WorkItem]


class Requirement(Extracted):
    id: str
    quote_found: bool = True
    feasibility: Feasibility = "needs_clarification"
    explanation: str = ""
    sources: list[str] = []
    acceptance_criteria: list[str] = []
    questions: list[str] = []
    tasks: list[WorkItem] = []
    change: Change = "added"
    out_of_scope: bool = False


class Matched(BaseModel):
    baseline_id: str  # empty string for a new requirement
    change: Change
    description: str
    quote: str
    certainty: Literal["confirmed", "unclear"]
    priority: Literal["must", "should", "could"]


class Comparison(BaseModel):
    items: list[Matched]
    constraints: list[str]
    open_questions: list[str]


class Narrative(BaseModel):
    objective: str
    current_problem: str
    proposed_solution: str
    exclusions: list[str]
    dependencies: list[str]
    client_responsibilities: list[str]
    risks: list[str]


class Version(BaseModel):
    number: int
    meeting: str
    requirements: list[Requirement]
    constraints: list[str]
    open_questions: list[str]
    narrative: Narrative
    status: Literal["draft", "approved", "rejected"] = "draft"
    baseline: int | None = None
    reviewer: str = ""
    review_note: str = ""
    reviewed_at: str = ""


class Project(BaseModel):
    name: str
    transcripts: dict[str, str] = {}
    versions: list[Version] = []

    def approved(self) -> Version | None:
        return next((v for v in reversed(self.versions) if v.status == "approved"), None)
