from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.session import get_db
from app.models.article import Article
from app.models.category import Category
from app.models.resource import StudyResource
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate
from app.utils.slug import slugify

router = APIRouter(prefix="/categories", tags=["Categories"])


def serialize_category(cat: Category, articles_count: int = 0, resources_count: int = 0) -> CategoryOut:
    return CategoryOut(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        color=cat.color,
        icon=cat.icon,
        articles_count=articles_count,
        resources_count=resources_count,
        created_at=cat.created_at,
    )


@router.get("", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    categories = db.query(Category).order_by(Category.name.asc()).all()
    article_counts = dict(
        db.query(Article.category_id, func.count(Article.id))
        .filter(Article.status == "published")
        .group_by(Article.category_id)
        .all()
    )
    resource_counts = dict(
        db.query(StudyResource.category_id, func.count(StudyResource.id))
        .filter(StudyResource.is_published.is_(True))
        .group_by(StudyResource.category_id)
        .all()
    )
    return [
        serialize_category(
            cat,
            articles_count=int(article_counts.get(cat.id, 0)),
            resources_count=int(resource_counts.get(cat.id, 0)),
        )
        for cat in categories
    ]


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    slug = slugify(payload.slug.strip() if payload.slug else name)

    if db.query(Category).filter(func.lower(Category.name) == name.lower()).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A category with this name already exists.",
        )
    if db.query(Category).filter(Category.slug == slug).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A category with this slug already exists.",
        )

    cat = Category(
        name=name,
        slug=slug,
        description=payload.description.strip(),
        color=payload.color.strip() or "#6366f1",
        icon=payload.icon.strip() or "code-2",
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return serialize_category(cat, 0, 0)


@router.put("/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    if payload.name is not None:
        new_name = payload.name.strip()
        dup = (
            db.query(Category)
            .filter(func.lower(Category.name) == new_name.lower(), Category.id != cat.id)
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another category already uses this name.",
            )
        cat.name = new_name

    if payload.slug is not None:
        new_slug = slugify(payload.slug.strip())
        dup = db.query(Category).filter(Category.slug == new_slug, Category.id != cat.id).first()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another category already uses this slug.",
            )
        cat.slug = new_slug

    if payload.description is not None:
        cat.description = payload.description.strip()
    if payload.color is not None:
        cat.color = payload.color.strip() or "#6366f1"
    if payload.icon is not None:
        cat.icon = payload.icon.strip() or "code-2"

    db.commit()
    db.refresh(cat)
    art_count = (
        db.query(func.count(Article.id))
        .filter(Article.category_id == cat.id, Article.status == "published")
        .scalar()
        or 0
    )
    res_count = (
        db.query(func.count(StudyResource.id))
        .filter(StudyResource.category_id == cat.id, StudyResource.is_published.is_(True))
        .scalar()
        or 0
    )
    return serialize_category(cat, int(art_count), int(res_count))


@router.delete("/{category_id}")
def delete_category(
    category_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    db.delete(cat)
    db.commit()
    return {"message": "Category deleted successfully.", "id": category_id}
