"""Build documents from data in code, so totals and lists always agree."""
from datetime import datetime, timezone

from . import config
from .schemas import Project, Requirement, Version


def hours(reqs: list[Requirement]) -> tuple[float, float, float]:
    tasks = [t for r in reqs if r.change != "removed" for t in r.tasks]
    return (sum(t.low_hours for t in tasks), sum(t.likely_hours for t in tasks),
            sum(t.high_hours for t in tasks))


def bullets(items: list[str]) -> str:
    return "\n".join(f"- {i}" for i in items) or "- None recorded"


def change_report(version: Version) -> str:
    if version.baseline is None:
        return "First version; there is nothing to compare with."
    groups = {"Added (outside the agreed scope, quote extra)": "added",
              "Modified": "modified", "Removed": "removed"}
    return "\n\n".join(
        f"**{title}**\n" + bullets([f"{r.id}: {r.description}" for r in version.requirements
                                    if r.change == kind])
        for title, kind in groups.items())


def task_table(version: Version) -> str:
    rows = ["| Requirement | Task | Low | Likely | High |", "|---|---|---|---|---|"]
    for req in version.requirements:
        if req.change != "removed":
            rows += [f"| {req.id} | {t.task.replace('|', '/')} | {t.low_hours:g} | "
                     f"{t.likely_hours:g} | {t.high_hours:g} |" for t in req.tasks]
    return "\n".join(rows)


def scope_of_work(project: Project, version: Version) -> str:
    n = version.narrative
    live = [r for r in version.requirements if r.change != "removed"]
    items = []
    for r in live:
        note = " **(extra, not in the agreed scope)**" if r.out_of_scope else ""
        unclear = " *(to be confirmed)*" if r.certainty == "unclear" else ""
        items.append(f"### {r.id}: {r.description}{note}{unclear}\n"
                     f"Approach: {r.feasibility.replace('_', ' ')}. {r.explanation}\n\n"
                     f"Accepted when:\n{bullets(r.acceptance_criteria)}")
    questions = version.open_questions + [q for r in live for q in r.questions]
    return "\n\n".join([
        f"# Scope of Work: {project.name} (version {version.number})",
        f"## Objective\n{n.objective}", f"## Current problem\n{n.current_problem}",
        f"## Proposed solution\n{n.proposed_solution}",
        "## Deliverables\n" + "\n\n".join(items),
        f"## Exclusions\n{bullets(n.exclusions)}",
        f"## Dependencies and constraints\n{bullets(n.dependencies + version.constraints)}",
        f"## Your responsibilities\n{bullets(n.client_responsibilities)}",
        f"## Risks\n{bullets(n.risks)}",
        f"## Open questions\n{bullets(list(dict.fromkeys(questions)))}"])


def proposal(project: Project, version: Version) -> str:
    low, likely, high = hours(version.requirements)
    rate = config.HOURLY_RATE
    extra = hours([r for r in version.requirements if r.out_of_scope])[1]
    price = (f"## Effort and price\nEstimated {likely:g} hours (range {low:g} to {high:g}).\n"
             f"At INR {rate:,.0f} per hour: INR {likely * rate:,.0f} "
             f"(range INR {low * rate:,.0f} to {high * rate:,.0f}), before taxes.")
    if extra:
        price += f"\n\nOf this, {extra:g} hours (INR {extra * rate:,.0f}) is new work, quoted as extra."
    parts = [scope_of_work(project, version), price]
    if version.baseline is not None:
        parts.append(f"## Changes since version {version.baseline}\n{change_report(version)}")
    parts.append("## Next step\nPlease confirm the open questions and approve this proposal in writing.")
    return "\n\n".join(parts)


def review(project: Project, number: int, reviewer: str, approve: bool, note: str = "") -> None:
    version = project.versions[number - 1]
    if number != len(project.versions) or version.status != "draft":
        raise ValueError("Only the latest draft can be reviewed.")
    if not reviewer.strip():
        raise ValueError("Enter the reviewer's name.")
    version.status = "approved" if approve else "rejected"
    version.reviewer, version.review_note = reviewer.strip(), note.strip()
    version.reviewed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")


def client_copy(project: Project, number: int) -> str:
    """The only route to a client-ready file."""
    version = project.versions[number - 1]
    if version.status != "approved":
        raise PermissionError("A human must approve this version before it can reach the client.")
    return proposal(project, version)
