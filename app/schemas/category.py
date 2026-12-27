from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    slug: Optional[str] = Field(default=None, max_length=80)
    description: str = Field(default="", max_length=500)
    color: str = Field(default="#6366f1", max_length=30)
    icon: str = Field(default="code-2", max_length=40)


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    slug: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)
    color: Optional[str] = Field(default=None, max_length=30)
    icon: Optional[str] = Field(default=None, max_length=40)


class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    color: str
    icon: str
    articles_count: int = 0
    resources_count: int = 0
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
