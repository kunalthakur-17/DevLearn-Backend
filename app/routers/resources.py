import math
import mimetypes
import os
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.dependencies import require_admin
from app.database.seed import SEED_RESOURCES
from app.database.session import get_db
from app.models.category import Category
from app.models.resource import StudyResource
from app.models.user import User
from app.schemas.category import CategoryOut
from app.schemas.resource import PaginatedResources, ResourceOut, ResourceUpdate
from app.utils.slug import slugify

router = APIRouter(prefix="/resources", tags=["Study Resources"])

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".md",
    ".txt",
    ".zip",
    ".csv",
    ".json",
    ".py",
    ".js",
    ".ts",
    ".sql",
    ".docx",
    ".pptx",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}

ALLOWED_TYPES = {"pdf", "cheatsheet", "notes", "template", "interview-prep", "other"}


def get_upload_dir() -> Path:
    settings = get_settings()
    path = Path(settings.UPLOAD_DIR).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _safe_resolve_file(stored_filename: str) -> Path:
    """Resolve stored_filename inside UPLOAD_DIR using basename only to prevent path traversal."""
    upload_dir = get_upload_dir()
    candidate = (upload_dir / Path(stored_filename).name).resolve()
    if upload_dir not in candidate.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path.")
    return candidate


def serialize_resource(res: StudyResource) -> ResourceOut:
    settings = get_settings()
    category_out = (
        CategoryOut(
            id=res.category.id,
            name=res.category.name,
            slug=res.category.slug,
            description=res.category.description,
            color=res.category.color,
            icon=res.category.icon,
            created_at=res.category.created_at,
        )
        if res.category
        else None
    )
    return ResourceOut(
        id=res.id,
        title=res.title,
        slug=res.slug,
        description=res.description,
        resource_type=res.resource_type,
        original_filename=res.original_filename,
        content_type=res.content_type,
        file_size_bytes=res.file_size_bytes,
        downloads_count=res.downloads_count,
        is_published=res.is_published,
        category=category_out,
        download_url=f"{settings.API_V1_PREFIX}/resources/{res.id}/download",
        created_at=res.created_at,
        updated_at=res.updated_at,
    )


def _unique_resource_slug(db: Session, title: str) -> str:
    base = slugify(title)
    slug = base
    counter = 1
    while db.query(StudyResource).filter(StudyResource.slug == slug).first():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


@router.get("", response_model=PaginatedResources)
def list_resources(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = (
        db.query(StudyResource)
        .options(joinedload(StudyResource.category))
        .filter(StudyResource.is_published.is_(True))
    )

    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                StudyResource.title.ilike(term),
                StudyResource.description.ilike(term),
                StudyResource.original_filename.ilike(term),
            )
        )

    if category and category.strip():
        query = query.join(Category, StudyResource.category_id == Category.id).filter(
            Category.slug == category.strip().lower()
        )

    if resource_type and resource_type.strip():
        query = query.filter(StudyResource.resource_type == resource_type.strip().lower())

    total = query.count()
    items = (
        query.order_by(desc(StudyResource.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResources(
        items=[serialize_resource(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


def _attachment_headers(original_filename: str) -> dict[str, str]:
    safe_name = Path(original_filename).name.replace('"', "") or "download"
    return {"Content-Disposition": f'attachment; filename="{safe_name}"'}


@router.get("/{resource_id}/download")
def download_resource(resource_id: int, db: Session = Depends(get_db)):
    res = (
        db.query(StudyResource)
        .filter(StudyResource.id == resource_id, StudyResource.is_published.is_(True))
        .first()
    )
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")

    file_path = _safe_resolve_file(res.stored_filename)
    if file_path.exists() and file_path.is_file():
        res.downloads_count += 1
        db.commit()
        return FileResponse(
            path=str(file_path),
            media_type=res.content_type or "application/octet-stream",
            filename=Path(res.original_filename).name,
        )

    # Fallback to persistent DB blob (survives ephemeral/serverless /tmp wipes)
    file_bytes = res.file_data
    if file_bytes is None:
        seed_match = next(
            (item for item in SEED_RESOURCES if item["stored_filename"] == res.stored_filename),
            None,
        )
        if seed_match is not None:
            file_bytes = seed_match["body"].encode("utf-8")
            res.file_data = file_bytes

    if file_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file is unavailable on the server.",
        )

    try:
        file_path.write_bytes(file_bytes)
    except OSError:
        pass

    res.downloads_count += 1
    db.commit()

    return Response(
        content=file_bytes,
        media_type=res.content_type or "application/octet-stream",
        headers=_attachment_headers(res.original_filename),
    )


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def upload_resource(
    title: str = Form(..., min_length=2, max_length=180),
    description: str = Form(default="", max_length=2000),
    resource_type: str = Form(default="cheatsheet"),
    category_id: Optional[str] = Form(default=None),
    is_published: bool = Form(default=True),
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File name is required.")

    original_name = Path(file.filename).name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    normalized_type = resource_type.strip().lower()
    if normalized_type not in ALLOWED_TYPES:
        normalized_type = "other"

    parsed_category_id: Optional[int] = None
    if category_id is not None and category_id.strip() != "":
        try:
            parsed_category_id = int(category_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid category_id."
            )
        if not db.query(Category).filter(Category.id == parsed_category_id).first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB upload limit.",
        )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = get_upload_dir() / stored_name
    try:
        dest.write_bytes(content)
    except OSError:
        pass

    guessed_mime, _ = mimetypes.guess_type(original_name)
    content_type = file.content_type or guessed_mime or "application/octet-stream"

    resource = StudyResource(
        title=title.strip(),
        slug=_unique_resource_slug(db, title.strip()),
        description=description.strip(),
        resource_type=normalized_type,
        category_id=parsed_category_id,
        uploaded_by_id=admin.id,
        original_filename=original_name,
        stored_filename=stored_name,
        content_type=content_type,
        file_data=content,
        file_size_bytes=len(content),
        is_published=is_published,
    )
    db.add(resource)
    db.commit()

    loaded = (
        db.query(StudyResource)
        .options(joinedload(StudyResource.category))
        .filter(StudyResource.id == resource.id)
        .first()
    )
    assert loaded is not None
    return serialize_resource(loaded)


@router.put("/{resource_id}", response_model=ResourceOut)
def update_resource(
    resource_id: int,
    payload: ResourceUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resource = db.query(StudyResource).filter(StudyResource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")

    if payload.title is not None:
        resource.title = payload.title.strip()
    if payload.description is not None:
        resource.description = payload.description.strip()
    if payload.resource_type is not None:
        norm = payload.resource_type.strip().lower()
        resource.resource_type = norm if norm in ALLOWED_TYPES else "other"
    if payload.category_id is not None:
        if payload.category_id == 0:
            resource.category_id = None
        else:
            if not db.query(Category).filter(Category.id == payload.category_id).first():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Category not found."
                )
            resource.category_id = payload.category_id
    if payload.is_published is not None:
        resource.is_published = payload.is_published

    db.commit()
    loaded = (
        db.query(StudyResource)
        .options(joinedload(StudyResource.category))
        .filter(StudyResource.id == resource.id)
        .first()
    )
    assert loaded is not None
    return serialize_resource(loaded)


@router.delete("/{resource_id}")
def delete_resource(
    resource_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resource = db.query(StudyResource).filter(StudyResource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")

    stored = resource.stored_filename
    db.delete(resource)
    db.commit()

    try:
        file_path = _safe_resolve_file(stored)
        if file_path.exists():
            os.remove(file_path)
    except (HTTPException, OSError):
        pass

    return {"message": "Resource deleted successfully.", "id": resource_id}
