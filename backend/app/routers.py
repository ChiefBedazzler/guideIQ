"""HTTP API for guide projects, screenshots, examples, and Word export."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app.docx_builder import generate_guides
from app.examples import list_references, reference_section
from app.issg import parse_issg
from app.models import GuideProject
from app.tenant_config import parse_tenant_config
from app import store

router = APIRouter()

ALLOWED_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/gif": "gif",
}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_ISSG_BYTES = 8 * 1024 * 1024


class CreateGuide(BaseModel):
    app_name: str
    company_name: str = ""


def _missing(project_id: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Guide '{project_id}' was not found")


@router.get("/guides")
def get_guides() -> list[dict[str, str]]:
    return store.list_projects()


@router.post("/guides", status_code=201)
def post_guide(body: CreateGuide) -> GuideProject:
    name = body.app_name.strip()
    company = body.company_name.strip()
    if not company:
        raise HTTPException(status_code=400, detail="Enter a company name")
    if not name:
        raise HTTPException(status_code=400, detail="Enter an application name")
    return store.create_project(name, company)


@router.get("/guides/{project_id}")
def get_guide(project_id: str) -> GuideProject:
    try:
        return store.load_project(project_id)
    except FileNotFoundError:
        raise _missing(project_id) from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/guides/{project_id}")
def put_guide(project_id: str, project: GuideProject) -> GuideProject:
    try:
        existing = store.load_project(project_id)
    except FileNotFoundError:
        raise _missing(project_id) from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    project.id = existing.id
    project.created_at = existing.created_at
    return store.save_project(project)


@router.delete("/guides/{project_id}", status_code=204)
def remove_guide(project_id: str) -> None:
    try:
        store.delete_project(project_id)
    except FileNotFoundError:
        raise _missing(project_id) from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/guides/{project_id}/images")
async def post_image(project_id: str, file: UploadFile) -> dict[str, str]:
    try:
        store.load_project(project_id)
    except FileNotFoundError:
        raise _missing(project_id) from None
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Upload a PNG, JPEG, or GIF screenshot")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Screenshots need to be 15 MB or smaller")
    from app.models import uid

    image_id = uid()
    extension = ALLOWED_TYPES[content_type]
    path = store.image_dir(project_id) / f"{image_id}.{extension}"
    path.write_bytes(data)
    return {"id": image_id, "filename": path.name}


@router.post("/guides/{project_id}/issg")
async def post_issg(project_id: str, file: UploadFile) -> dict:
    try:
        store.load_project(project_id)
    except FileNotFoundError:
        raise _missing(project_id) from None
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="Upload an .xlsx security group sheet")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty")
    if len(data) > MAX_ISSG_BYTES:
        raise HTTPException(status_code=400, detail="Security group sheets need to be 8 MB or smaller")
    try:
        parsed = parse_issg(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "security_group_name": parsed.security_group_name,
        "isu_names": parsed.isu_names,
        "source_filename": filename,
        "columns": parsed.columns,
        "rows": parsed.rows,
    }


@router.post("/guides/{project_id}/tenant-config")
async def post_tenant_config(project_id: str, file: UploadFile) -> dict:
    try:
        store.load_project(project_id)
    except FileNotFoundError:
        raise _missing(project_id) from None
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="Upload an .xlsx tenant configuration sheet")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty")
    if len(data) > MAX_ISSG_BYTES:
        raise HTTPException(status_code=400, detail="Tenant configuration sheets need to be 8 MB or smaller")
    try:
        items = parse_tenant_config(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "source_filename": filename,
        "items": [
            {"implementation_type": item.implementation_type, "instances": item.instances}
            for item in items
        ],
    }


@router.get("/guides/{project_id}/images/{image_id}")
def get_image(project_id: str, image_id: str) -> FileResponse:
    try:
        path = store.find_image(project_id, image_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if path is None:
        raise HTTPException(status_code=404, detail="Screenshot was not found")
    media = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
    }.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media)


@router.post("/guides/{project_id}/generate")
def post_generate(project_id: str) -> dict[str, str]:
    try:
        project = store.load_project(project_id)
        images = store.load_images(project_id)
        generate_guides(project, images, store.output_dir(project_id))
    except FileNotFoundError:
        raise _missing(project_id) from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    base = f"/api/guides/{project_id}/download"
    return {"deployment": f"{base}/deployment", "user": f"{base}/user", "both": f"{base}/both"}


def _output_file(project_id: str, kind: str) -> Path:
    folder = store.output_dir(project_id)
    label = "Deployment" if kind == "deployment" else "User"
    matches = sorted(folder.glob(f"*BoW {label} Guide - *.docx"))
    if not matches:
        raise HTTPException(status_code=404, detail="Create the Word files first")
    return matches[-1]


@router.get("/guides/{project_id}/download/deployment")
def download_deployment(project_id: str) -> FileResponse:
    path = _output_file(project_id, "deployment")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=path.name,
    )


@router.get("/guides/{project_id}/download/user")
def download_user(project_id: str) -> FileResponse:
    path = _output_file(project_id, "user")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=path.name,
    )


@router.get("/guides/{project_id}/download/both")
def download_both(project_id: str) -> StreamingResponse:
    deployment = _output_file(project_id, "deployment")
    user = _output_file(project_id, "user")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(deployment, deployment.name)
        archive.write(user, user.name)
    buffer.seek(0)
    try:
        project = store.load_project(project_id)
        company = project.company_name.strip()
        prefix = f"{company} - " if company else ""
        filename = f"{prefix}BoW Guides - {project.app_name}.zip"
    except FileNotFoundError:
        filename = "BoW Guides.zip"
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/examples")
def get_examples() -> list[dict[str, str]]:
    return list_references()


@router.get("/examples/{reference_id}")
def get_example(reference_id: str, guide: str = "deployment", heading: str = "") -> dict:
    if not heading.strip():
        raise HTTPException(status_code=400, detail="Choose a section to compare")
    try:
        return reference_section(reference_id, guide, heading)
    except KeyError:
        raise HTTPException(status_code=404, detail="That reference guide was not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
