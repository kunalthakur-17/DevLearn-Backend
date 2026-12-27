from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_admin
from app.database.session import get_db
from app.models.article import Article
from app.models.category import Category
from app.models.comment import Comment
from app.models.resource import StudyResource
from app.models.user import User
from app.routers.articles import serialize_article_item
from app.routers.resources import serialize_resource
from app.schemas.article import ArticleListItem
from app.schemas.resource import ResourceOut

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


class AdminOverviewOut(BaseModel):
    total_articles: int
    published_articles: int
    draft_articles: int
    total_categories: int
    total_resources: int
    total_downloads: int
    total_comments: int
    pending_comments: int
    total_views: int
    total_likes: int


@router.get("/overview", response_model=AdminOverviewOut)
def get_admin_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return AdminOverviewOut(
        total_articles=int(db.query(func.count(Article.id)).scalar() or 0),
        published_articles=int(
            db.query(func.count(Article.id)).filter(Article.status == "published").scalar() or 0
        ),
        draft_articles=int(
            db.query(func.count(Article.id)).filter(Article.status == "draft").scalar() or 0
        ),
        total_categories=int(db.query(func.count(Category.id)).scalar() or 0),
        total_resources=int(db.query(func.count(StudyResource.id)).scalar() or 0),
        total_downloads=int(
            db.query(func.coalesce(func.sum(StudyResource.downloads_count), 0)).scalar() or 0
        ),
        total_comments=int(db.query(func.count(Comment.id)).scalar() or 0),
        pending_comments=int(
            db.query(func.count(Comment.id)).filter(Comment.is_approved.is_(False)).scalar() or 0
        ),
        total_views=int(db.query(func.coalesce(func.sum(Article.views_count), 0)).scalar() or 0),
        total_likes=int(db.query(func.coalesce(func.sum(Article.likes_count), 0)).scalar() or 0),
    )


@router.get("/articles", response_model=List[ArticleListItem])
def list_all_articles_admin(
    q: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status", pattern="^(draft|published)$"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Article).options(
        joinedload(Article.category),
        joinedload(Article.author),
    )
    if status_filter:
        query = query.filter(Article.status == status_filter)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Article.title.ilike(term), Article.summary.ilike(term)))

    articles = query.order_by(desc(Article.updated_at)).limit(200).all()
    ids = [a.id for a in articles]
    counts: dict[int, int] = {}
    if ids:
        counts = dict(
            db.query(Comment.article_id, func.count(Comment.id))
            .filter(Comment.article_id.in_(ids))
            .group_by(Comment.article_id)
            .all()
        )
    return [serialize_article_item(a, int(counts.get(a.id, 0))) for a in articles]


@router.get("/resources", response_model=List[ResourceOut])
def list_all_resources_admin(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    resources = (
        db.query(StudyResource)
        .options(joinedload(StudyResource.category))
        .order_by(desc(StudyResource.created_at))
        .all()
    )
    return [serialize_resource(r) for r in resources]
