import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.content import CMSPage
from src.schemas.cms import (
    CreatePageRequest,
    MessageResponse,
    PageResponse,
    PagesListResponse,
    UpdatePageRequest,
)

router = APIRouter(prefix="/cms", tags=["cms"])


@router.get("/slug/{slug}")
async def get_public_page(
    slug: str,
    db: AsyncSession = Depends(get_db),
) -> PageResponse:
    result = await db.execute(
        select(CMSPage).where(
            CMSPage.slug == slug,
            CMSPage.status == "PUBLISHED",
        )
    )
    page = result.scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")

    return PageResponse(page={
        "id": str(page.id),
        "slug": page.slug,
        "title": page.title,
        "content": page.content,
        "meta_title": page.meta_title,
        "meta_description": page.meta_description,
        "page_type": page.page_type,
        "featured_image": page.featured_image,
        "published_at": page.published_at.isoformat() if page.published_at else None,
        "updated_at": page.updated_at.isoformat() if page.updated_at else None,
    })


@router.get("")
async def get_all_pages(
    status: str | None = Query(None),
    page_type: str | None = Query(None),
    search: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PagesListResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    where = []
    if status:
        where.append(CMSPage.status == status)
    if page_type:
        where.append(CMSPage.page_type == page_type)
    if search:
        where.append(
            (CMSPage.title.ilike(f"%{search}%")) | (CMSPage.slug.ilike(f"%{search}%"))
        )

    result = await db.execute(
        select(CMSPage)
        .where(*where)
        .order_by(CMSPage.updated_at.desc())
    )
    pages = result.scalars().all()

    return PagesListResponse(pages=[
        {
            "id": str(p.id),
            "slug": p.slug,
            "title": p.title,
            "page_type": p.page_type,
            "status": p.status,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            "published_at": p.published_at.isoformat() if p.published_at else None,
        }
        for p in pages
    ])


@router.get("/{page_id}")
async def get_page(
    page_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(select(CMSPage).where(CMSPage.id == page_id))
    page = result.scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")

    return PageResponse(page={
        "id": str(page.id),
        "slug": page.slug,
        "title": page.title,
        "content": page.content,
        "meta_title": page.meta_title,
        "meta_description": page.meta_description,
        "keywords": page.keywords,
        "status": page.status,
        "page_type": page.page_type,
        "featured_image": page.featured_image,
        "created_at": page.created_at.isoformat() if page.created_at else None,
        "updated_at": page.updated_at.isoformat() if page.updated_at else None,
        "published_at": page.published_at.isoformat() if page.published_at else None,
    })


@router.post("", status_code=201)
async def create_page(
    payload: CreatePageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    existing = await db.execute(
        select(CMSPage).where(CMSPage.slug == payload.slug)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="A page with this slug already exists")

    page = CMSPage(
        slug=payload.slug,
        title=payload.title,
        content=payload.content,
        meta_title=payload.meta_title,
        meta_description=payload.meta_description,
        keywords=payload.keywords,
        status=payload.status,
        page_type=payload.page_type,
        featured_image=payload.featured_image,
        author_id=str(current_user.id),
        published_at=datetime.utcnow() if payload.status == "PUBLISHED" else None,
    )
    db.add(page)
    await db.flush()
    await db.refresh(page)

    return MessageResponse(
        message="Page created successfully",
        page={"id": str(page.id), "slug": page.slug, "title": page.title},
    )


@router.put("/{page_id}")
async def update_page(
    page_id: uuid.UUID,
    payload: UpdatePageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(select(CMSPage).where(CMSPage.id == page_id))
    page = result.scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")

    update_data = payload.model_dump(exclude_unset=True)

    if payload.slug and payload.slug != page.slug:
        slug_exists = await db.execute(
            select(CMSPage).where(CMSPage.slug == payload.slug)
        )
        if slug_exists.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="A page with this slug already exists")

    was_published = page.status == "PUBLISHED"
    is_now_published = payload.status == "PUBLISHED"

    if not was_published and is_now_published:
        update_data["published_at"] = datetime.utcnow()

    for field, value in update_data.items():
        setattr(page, field, value)
    db.add(page)
    await db.flush()

    return MessageResponse(
        message="Page updated successfully",
        page={"id": str(page.id)},
    )


@router.delete("/{page_id}")
async def delete_page(
    page_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(select(CMSPage).where(CMSPage.id == page_id))
    page = result.scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")

    await db.delete(page)
    await db.flush()

    return MessageResponse(message="Page deleted successfully")


@router.post("/{page_id}/duplicate", status_code=201)
async def duplicate_page(
    page_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(select(CMSPage).where(CMSPage.id == page_id))
    original = result.scalar_one_or_none()
    if not original:
        raise HTTPException(status_code=404, detail="Page not found")

    new_slug = f"{original.slug}-copy"
    counter = 1
    while True:
        exists = await db.execute(select(CMSPage).where(CMSPage.slug == new_slug))
        if not exists.scalar_one_or_none():
            break
        counter += 1
        new_slug = f"{original.slug}-copy-{counter}"

    dup = CMSPage(
        slug=new_slug,
        title=f"{original.title} (Copy)",
        content=original.content,
        meta_title=original.meta_title,
        meta_description=original.meta_description,
        keywords=original.keywords,
        status="DRAFT",
        page_type=original.page_type,
        featured_image=original.featured_image,
    )
    db.add(dup)
    await db.flush()
    await db.refresh(dup)

    return MessageResponse(
        message="Page duplicated successfully",
        page={"id": str(dup.id), "slug": dup.slug, "title": dup.title},
    )
