import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_optional_user, require_admin
from app.database.session import get_db
from app.models.article import Article
from app.models.category import Category
from app.models.comment import Comment
from app.models.user import User
from app.schemas.article import (
    ArticleAuthorOut,
    ArticleCreate,
    ArticleDetail,
    ArticleListItem,
    ArticleUpdate,
    PaginatedArticles,
)
from app.schemas.category import CategoryOut
from app.utils.slug import estimate_reading_time, slugify

router = APIRouter(prefix="/articles", tags=["Articles"])


def _parse_tags(tags_csv: str) -> list[str]:
    """Split stored comma-separated tags into trimmed display strings."""
    return [t.strip() for t in (tags_csv or "").split(",") if t.strip()]


def _join_tags(tags: list[str]) -> str:
    """Deduplicate tags case-insensitively and cap at 12 tags per article."""
    seen: list[str] = []
    for raw in tags:
        clean = raw.strip()
        if clean and clean.lower() not in {x.lower() for x in seen}:
            seen.append(clean)
    return ", ".join(seen[:12])


def _unique_slug(db: Session, title: str, exclude_id: Optional[int] = None) -> str:
    """Generate a URL slug from title, appending an incrementing suffix on collisions."""
    base = slugify(title)
    slug = base
    counter = 1
    while True:
        q = db.query(Article).filter(Article.slug == slug)
        if exclude_id is not None:
            q = q.filter(Article.id != exclude_id)
        if not q.first():
            return slug
        slug = f"{base}-{counter}"
        counter += 1


def _get_article_by_id_or_slug(db: Session, id_or_slug: str) -> Article:
    """Fetch an article by numeric primary key or string slug with eager-loaded relations."""
    query = db.query(Article).options(
        joinedload(Article.category),
        joinedload(Article.author),
    )
    if id_or_slug.isdigit():
        article = query.filter(Article.id == int(id_or_slug)).first()
    else:
        article = query.filter(Article.slug == id_or_slug).first()
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    return article


def _comment_count(db: Session, article_id: int) -> int:
    return int(
        db.query(func.count(Comment.id))
        .filter(Comment.article_id == article_id, Comment.is_approved.is_(True))
        .scalar()
        or 0
    )


def serialize_article_item(article: Article, comments_count: int = 0) -> ArticleListItem:
    cat = (
        CategoryOut(
            id=article.category.id,
            name=article.category.name,
            slug=article.category.slug,
            description=article.category.description,
            color=article.category.color,
            icon=article.category.icon,
            created_at=article.category.created_at,
        )
        if article.category
        else None
    )
    author = (
        ArticleAuthorOut(
            id=article.author.id,
            username=article.author.username,
            full_name=article.author.full_name or article.author.username,
        )
        if article.author
        else None
    )
    return ArticleListItem(
        id=article.id,
        title=article.title,
        slug=article.slug,
        summary=article.summary,
        content_type=article.content_type,
        tags=_parse_tags(article.tags_csv),
        cover_image=article.cover_image,
        status=article.status,
        reading_time_minutes=article.reading_time_minutes,
        views_count=article.views_count,
        likes_count=article.likes_count,
        comments_count=comments_count,
        category=cat,
        author=author,
        published_at=article.published_at,
        created_at=article.created_at,
        updated_at=article.updated_at,
    )


def serialize_article_detail(article: Article, comments_count: int = 0) -> ArticleDetail:
    item = serialize_article_item(article, comments_count=comments_count)
    return ArticleDetail(**item.model_dump(), content=article.content)


@router.get("", response_model=PaginatedArticles)
def list_articles(
    q: Optional[str] = Query(None, description="Search title, summary, content, or tags"),
    category: Optional[str] = Query(None, description="Filter by category slug"),
    content_type: Optional[str] = Query(
        None, pattern="^(tutorial|article|interview-prep)$"
    ),
    sort: str = Query("latest", pattern="^(latest|popular)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(9, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Article)
        .options(joinedload(Article.category), joinedload(Article.author))
        .filter(Article.status == "published")
    )

    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Article.title.ilike(term),
                Article.summary.ilike(term),
                Article.content.ilike(term),
                Article.tags_csv.ilike(term),
            )
        )

    if category and category.strip():
        query = query.join(Category, Article.category_id == Category.id).filter(
            Category.slug == category.strip().lower()
        )

    if content_type:
        query = query.filter(Article.content_type == content_type)

    total = query.count()
    order_clause = (
        (desc(Article.views_count), desc(Article.likes_count))
        if sort == "popular"
        else (desc(Article.published_at), desc(Article.created_at))
    )
    items = (
        query.order_by(*order_clause)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    ids = [a.id for a in items]
    counts: dict[int, int] = {}
    if ids:
        counts = dict(
            db.query(Comment.article_id, func.count(Comment.id))
            .filter(Comment.article_id.in_(ids), Comment.is_approved.is_(True))
            .group_by(Comment.article_id)
            .all()
        )

    return PaginatedArticles(
        items=[serialize_article_item(a, int(counts.get(a.id, 0))) for a in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{id_or_slug}", response_model=ArticleDetail)
def get_article(
    id_or_slug: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = _get_article_by_id_or_slug(db, id_or_slug)
    if article.status != "published" and (not viewer or viewer.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")

    if article.status == "published":
        article.views_count += 1
        db.commit()
        db.refresh(article)

    return serialize_article_detail(article, comments_count=_comment_count(db, article.id))


@router.post("/{id_or_slug}/like")
def like_article(id_or_slug: str, db: Session = Depends(get_db)):
    article = _get_article_by_id_or_slug(db, id_or_slug)
    if article.status != "published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    article.likes_count += 1
    db.commit()
    return {"id": article.id, "likes_count": article.likes_count}


@router.post("", response_model=ArticleDetail, status_code=status.HTTP_201_CREATED)
def create_article(
    payload: ArticleCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if payload.category_id is not None:
        if not db.query(Category).filter(Category.id == payload.category_id).first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    summary = payload.summary.strip()
    if not summary:
        plain = " ".join(payload.content.split())
        summary = (plain[:220] + "...") if len(plain) > 220 else plain

    now = datetime.now(timezone.utc)
    article = Article(
        title=payload.title.strip(),
        slug=_unique_slug(db, payload.title.strip()),
        summary=summary,
        content=payload.content,
        content_type=payload.content_type,
        tags_csv=_join_tags(payload.tags),
        cover_image=payload.cover_image,
        status=payload.status,
        reading_time_minutes=estimate_reading_time(payload.content),
        author_id=admin.id,
        category_id=payload.category_id,
        published_at=now if payload.status == "published" else None,
    )
    db.add(article)
    db.commit()
    loaded = _get_article_by_id_or_slug(db, str(article.id))
    return serialize_article_detail(loaded, comments_count=0)


@router.put("/{article_id}", response_model=ArticleDetail)
def update_article(
    article_id: int,
    payload: ArticleUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    article = _get_article_by_id_or_slug(db, str(article_id))

    if payload.title is not None:
        article.title = payload.title.strip()
    if payload.summary is not None:
        article.summary = payload.summary.strip()
    if payload.content is not None:
        article.content = payload.content
        article.reading_time_minutes = estimate_reading_time(payload.content)
    if payload.content_type is not None:
        article.content_type = payload.content_type
    if payload.category_id is not None:
        if payload.category_id == 0:
            article.category_id = None
        else:
            if not db.query(Category).filter(Category.id == payload.category_id).first():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Category not found."
                )
            article.category_id = payload.category_id
    if payload.tags is not None:
        article.tags_csv = _join_tags(payload.tags)
    if payload.cover_image is not None:
        article.cover_image = payload.cover_image or None
    if payload.status is not None:
        if payload.status == "published" and article.status != "published":
            article.published_at = datetime.now(timezone.utc)
        article.status = payload.status

    db.commit()
    loaded = _get_article_by_id_or_slug(db, str(article.id))
    return serialize_article_detail(loaded, comments_count=_comment_count(db, article.id))


@router.delete("/{article_id}")
def delete_article(
    article_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    db.delete(article)
    db.commit()
    return {"message": "Article deleted successfully.", "id": article_id}
