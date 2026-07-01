from pydantic import BaseModel, Field


class CreatePageRequest(BaseModel):
    slug: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    meta_title: str | None = Field(None, max_length=60)
    meta_description: str | None = Field(None, max_length=160)
    keywords: str | None = Field(None, max_length=500)
    status: str = "DRAFT"
    page_type: str = "CUSTOM"
    featured_image: str | None = None


class UpdatePageRequest(BaseModel):
    slug: str | None = Field(None, min_length=1, max_length=100)
    title: str | None = Field(None, min_length=1, max_length=200)
    content: str | None = Field(None, min_length=1)
    meta_title: str | None = Field(None, max_length=60)
    meta_description: str | None = Field(None, max_length=160)
    keywords: str | None = Field(None, max_length=500)
    status: str | None = None
    page_type: str | None = None
    featured_image: str | None = None


class PageResponse(BaseModel):
    page: dict


class PagesListResponse(BaseModel):
    pages: list[dict]


class MessageResponse(BaseModel):
    message: str
    page: dict | None = None
