from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.category import CategoryOut


class ArticleCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    summary: str = Field(default="", max_length=600)
    content: str = Field(..., min_length=10)
    content_type: str = Field(default="tutorial", pattern="^(tutorial|article|interview-prep)$")
    category_id: Optional[int] = None
    tags: List[str] = Field(default_factory=list)
    cover_image: Optional[str] = None
    status: str = Field(default="published", pattern="^(draft|published)$")


class ArticleUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=600)
    content: Optional[str] = Field(default=None, min_length=10)
    content_type: Optional[str] = Field(default=None, pattern="^(tutorial|article|interview-prep)$")
    category_id: Optional[int] = None
    tags: Optional[List[str]] = None
    cover_image: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(draft|published)$")


class ArticleAuthorOut(BaseModel):
    id: int
    username: str
    full_name: str

    model_config = ConfigDict(from_attributes=True)


class ArticleListItem(BaseModel):
    id: int
    title: str
    slug: str
    summary: str
    content_type: str
    tags: List[str]
    cover_image: Optional[str] = None
    status: str
    reading_time_minutes: int
    views_count: int
    likes_count: int
    comments_count: int
    category: Optional[CategoryOut] = None
    author: Optional[ArticleAuthorOut] = None
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ArticleDetail(ArticleListItem):
    content: str


class PaginatedArticles(BaseModel):
    items: List[ArticleListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
