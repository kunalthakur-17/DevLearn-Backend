from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.category import CategoryOut


class ResourceUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=180)
    description: Optional[str] = Field(default=None, max_length=2000)
    resource_type: Optional[str] = Field(default=None, max_length=40)
    category_id: Optional[int] = None
    is_published: Optional[bool] = None


class ResourceOut(BaseModel):
    id: int
    title: str
    slug: str
    description: str
    resource_type: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    downloads_count: int
    is_published: bool
    category: Optional[CategoryOut] = None
    download_url: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedResources(BaseModel):
    items: List[ResourceOut]
    total: int
    page: int
    page_size: int
    total_pages: int
