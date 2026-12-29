from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_admin
from app.database.session import get_db
from app.models.article import Article
from app.models.comment import Comment
from app.models.user import User
from app.schemas.comment import AdminCommentOut, CommentCreate, CommentModerate, CommentOut

router = APIRouter(tags=["Comments"])


@router.get("/articles/{id_or_slug}/comments", response_model=List[CommentOut])
def list_article_comments(id_or_slug: str, db: Session = Depends(get_db)):
    """Return approved comments for a published article (public, no login required)."""
    article = (
        db.query(Article).filter(Article.id == int(id_or_slug)).first()
        if id_or_slug.isdigit()
        else db.query(Article).filter(Article.slug == id_or_slug).first()
    )
    if not article or article.status != "published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")

    comments = (
        db.query(Comment)
        .filter(Comment.article_id == article.id, Comment.is_approved.is_(True))
        .order_by(desc(Comment.created_at))
        .all()
    )
    return [CommentOut.model_validate(c) for c in comments]


@router.post(
    "/articles/{id_or_slug}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_visitor_comment(
    id_or_slug: str,
    payload: CommentCreate,
    db: Session = Depends(get_db),
):
    """Allow public visitors to post comments on published articles without registration."""
    article = (
        db.query(Article).filter(Article.id == int(id_or_slug)).first()
        if id_or_slug.isdigit()
        else db.query(Article).filter(Article.slug == id_or_slug).first()
    )
    if not article or article.status != "published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")

    comment = Comment(
        article_id=article.id,
        author_name=payload.author_name.strip(),
        author_email=payload.author_email.strip() if payload.author_email else None,
        content=payload.content.strip(),
        is_approved=True,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return CommentOut.model_validate(comment)


@router.get("/admin/comments", response_model=List[AdminCommentOut])
def list_all_comments_admin(
    q: Optional[str] = Query(None),
    approved: Optional[bool] = Query(None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Comment)
        .join(Article, Comment.article_id == Article.id)
        .options(joinedload(Comment.article))
    )
    if approved is not None:
        query = query.filter(Comment.is_approved.is_(approved))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Comment.content.ilike(term),
                Comment.author_name.ilike(term),
                Article.title.ilike(term),
            )
        )
    comments = query.order_by(desc(Comment.created_at)).limit(200).all()
    return [
        AdminCommentOut(
            id=c.id,
            article_id=c.article_id,
            author_name=c.author_name,
            author_email=c.author_email,
            content=c.content,
            is_approved=c.is_approved,
            created_at=c.created_at,
            article_title=c.article.title,
            article_slug=c.article.slug,
        )
        for c in comments
    ]


@router.patch("/admin/comments/{comment_id}", response_model=CommentOut)
def moderate_comment_admin(
    comment_id: int,
    payload: CommentModerate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    comment.is_approved = payload.is_approved
    db.commit()
    db.refresh(comment)
    return CommentOut.model_validate(comment)


@router.delete("/admin/comments/{comment_id}")
def delete_comment_admin(
    comment_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    db.delete(comment)
    db.commit()
    return {"message": "Comment deleted.", "id": comment_id}
