"""One JSON file per project."""
import re

from . import config
from .schemas import Project


def path_for(name: str):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "project"
    return config.DATA / "projects" / f"{slug}.json"


def load(name: str) -> Project:
    path = path_for(name)
    if path.exists():
        return Project.model_validate_json(path.read_text(encoding="utf-8"))
    return Project(name=name)


def save(project: Project) -> None:
    path = path_for(project.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(project.model_dump_json(indent=1), encoding="utf-8")
    temp.replace(path)


def names() -> list[str]:
    return [Project.model_validate_json(p.read_text(encoding="utf-8")).name
            for p in sorted((config.DATA / "projects").glob("*.json"))]
