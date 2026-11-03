"""JSON project files and uploaded screenshots on disk."""

from __future__ import annotations

import json
from pathlib import Path

from app.models import GuideProject, new_project, now_iso

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = ROOT / "data" / "projects"


def _dir(project_id: str) -> Path:
    _check_id(project_id)
    return PROJECTS / project_id


def _check_id(project_id: str) -> None:
    if not project_id or "/" in project_id or "\\" in project_id or project_id in {".", ".."}:
        raise ValueError("Invalid project id")
    if not all(char.isalnum() or char == "-" for char in project_id):
        raise ValueError("Invalid project id")


def list_projects() -> list[dict[str, str]]:
    PROJECTS.mkdir(parents=True, exist_ok=True)
    summaries = []
    for folder in PROJECTS.iterdir():
        path = folder / "project.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        summaries.append(
            {
                "id": data.get("id", folder.name),
                "app_name": data.get("app_name", "Untitled application"),
                "company_name": data.get("company_name", ""),
                "updated_at": data.get("updated_at", ""),
            }
        )
    summaries.sort(key=lambda item: item["updated_at"], reverse=True)
    return summaries


def create_project(app_name: str, company_name: str = "") -> GuideProject:
    project = new_project(app_name, company_name)
    save_project(project)
    return project


def load_project(project_id: str) -> GuideProject:
    path = _dir(project_id) / "project.json"
    if not path.exists():
        raise FileNotFoundError(project_id)
    return GuideProject.model_validate(json.loads(path.read_text(encoding="utf-8")))


def save_project(project: GuideProject) -> GuideProject:
    folder = _dir(project.id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "images").mkdir(exist_ok=True)
    (folder / "output").mkdir(exist_ok=True)
    project.updated_at = now_iso()
    payload = project.model_dump()
    target = folder / "project.json"
    temporary = folder / "project.json.tmp"
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(target)
    return project


def delete_project(project_id: str) -> None:
    folder = _dir(project_id)
    if not folder.exists():
        raise FileNotFoundError(project_id)
    for path in sorted(folder.rglob("*"), reverse=True):
        if path.is_file():
            path.unlink()
        else:
            path.rmdir()
    folder.rmdir()


def image_dir(project_id: str) -> Path:
    folder = _dir(project_id) / "images"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def output_dir(project_id: str) -> Path:
    folder = _dir(project_id) / "output"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def load_images(project_id: str) -> dict[str, bytes]:
    folder = image_dir(project_id)
    images: dict[str, bytes] = {}
    for path in folder.iterdir():
        if path.is_file():
            images[path.stem] = path.read_bytes()
    return images


def find_image(project_id: str, image_id: str) -> Path | None:
    _check_id(image_id)
    folder = image_dir(project_id)
    matches = list(folder.glob(f"{image_id}.*"))
    return matches[0] if matches else None
