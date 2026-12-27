from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CommentCreate(BaseModel):
    author_name: str = Field(..., min_length=2, max_length=100)
    author_email: Optional[str] = Field(default=None, max_length=255)
    content: str = Field(..., min_length=2, max_length=2000)


class CommentModerate(BaseModel):
    is_approved: bool


class CommentOut(BaseModel):
    id: int
    article_id: int
    author_name: str
    content: str
    is_approved: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminCommentOut(CommentOut):
    author_email: Optional[str] = None
    article_title: str
    article_slug: str
