"""Offline tests with a fake Claude and a fake Knowledge Brain."""
import asyncio

import pytest

from scope.agents import Team, quote_in, split_transcript
from scope.documents import client_copy, hours, proposal, review
from scope.kb_client import KbAnswer
from scope.schemas import (Comparison, Estimate, Extraction, Matched, Narrative, Project,
                           Verdict, WorkItem, Extracted)


class FakeLLM:
    async def structured(self, model, system, user, schema):
        if schema is Extraction:
            return Extraction(requirements=[
                Extracted(description="Area filter", quote="filter by area", certainty="confirmed", priority="must"),
                Extracted(description="WhatsApp alert", quote="never said", certainty="confirmed", priority="should"),
            ], constraints=[], open_questions=[])
        if schema is Comparison:
            common = {"quote": "", "certainty": "confirmed", "priority": "must"}
            return Comparison(items=[
                Matched(baseline_id="REQ-002", change="removed", description="WhatsApp alert", **common),
                Matched(baseline_id="", change="added", description="Video upload", **common),
            ], constraints=[], open_questions=[])
        if schema is Verdict:
            return Verdict(feasibility="existing_setting", explanation="e", acceptance_criteria=["works"],
                           questions_for_client=[])
        if schema is Estimate:
            return Estimate(tasks=[WorkItem(task="t", low_hours=4, likely_hours=2, high_hours=8, assumption="a")])
        return Narrative(objective="o", current_problem="p", proposed_solution="s", exclusions=[],
                         dependencies=[], client_responsibilities=[], risks=[])


async def no_evidence(_: str) -> KbAnswer:
    return KbAnswer(status="insufficient_evidence")


def test_follow_up_flow_and_approval_gate():
    team, project = Team(FakeLLM(), no_evidence), Project(name="P")
    first = asyncio.run(team.run(project, "A", "Client: filter by area please"))
    # No source means the model may not claim the product already does it.
    assert {r.feasibility for r in first.requirements} == {"needs_clarification"}
    assert [r.quote_found for r in first.requirements] == [True, False]
    assert hours(first.requirements) == (4, 8, 16)  # low and likely were swapped back
    with pytest.raises(PermissionError):
        client_copy(project, 1)
    with pytest.raises(ValueError):
        asyncio.run(team.run(project, "C", "follow up"))
    review(project, 1, "Asha", True)
    assert "Scope of Work" in client_copy(project, 1)

    second = asyncio.run(team.run(project, "C", "add video"))
    changes = {r.id: (r.change, r.out_of_scope) for r in second.requirements}
    assert changes == {"REQ-001": ("unchanged", False), "REQ-002": ("removed", False),
                       "REQ-003": ("added", True)}
    assert hours(second.requirements)[1] == 8
    assert "quoted as extra" in proposal(project, second)


def test_long_transcripts_are_split_with_overlap():
    text = "\n".join(f"line {n} " + "x" * 90 for n in range(300))
    parts = split_transcript(text, size=5000)
    assert len(parts) > 3
    assert parts[0].splitlines()[-1] in parts[1]
    assert quote_in("Make the search, better!", "make the search better")
