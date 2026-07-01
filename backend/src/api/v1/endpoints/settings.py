from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.content import SiteSettings
from src.schemas.settings import UpdateSettingsRequest, UploadLogoRequest

router = APIRouter(prefix="/settings", tags=["settings"])


async def _get_or_create_settings(db: AsyncSession) -> SiteSettings:
    result = await db.execute(select(SiteSettings).where(SiteSettings.id == "default"))
    settings = result.scalar_one_or_none()
    if not settings:
        settings = SiteSettings(id="default")
        db.add(settings)
        await db.flush()
        await db.refresh(settings)
    return settings


@router.get("")
async def get_settings(
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = await _get_or_create_settings(db)
    return {"settings": {
        "id": settings.id,
        "site_name": settings.site_name,
        "tagline": settings.tagline,
        "description": settings.description,
        "keywords": settings.keywords,
        "author": settings.author,
        "og_image": settings.og_image,
        "favicon": settings.favicon,
        "logo": settings.logo,
        "logo_alt": settings.logo_alt,
        "contact_email": settings.contact_email,
        "contact_phone": settings.contact_phone,
        "contact_address": settings.contact_address,
        "social_facebook": settings.social_facebook,
        "social_twitter": settings.social_twitter,
        "social_instagram": settings.social_instagram,
        "social_linkedin": settings.social_linkedin,
        "analytics_code": settings.analytics_code,
        "enabled": settings.enabled,
    }}


@router.put("")
async def update_settings(
    payload: UpdateSettingsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    settings = await _get_or_create_settings(db)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(settings, field, value)
    db.add(settings)
    await db.flush()

    return {
        "message": "Settings updated successfully",
        "settings": {
            "id": settings.id,
            "site_name": settings.site_name,
            "logo": settings.logo,
        },
    }


@router.post("/upload-logo")
async def upload_logo(
    payload: UploadLogoRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    if not payload.logo:
        raise HTTPException(status_code=400, detail="Logo URL is required")

    settings = await _get_or_create_settings(db)
    settings.logo = payload.logo
    db.add(settings)
    await db.flush()

    return {"message": "Logo uploaded successfully", "logo": settings.logo}


@router.post("/upload-favicon")
async def upload_favicon(
    payload: UploadLogoRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    if not payload.favicon:
        raise HTTPException(status_code=400, detail="Favicon URL is required")

    settings = await _get_or_create_settings(db)
    settings.favicon = payload.favicon
    db.add(settings)
    await db.flush()

    return {"message": "Favicon uploaded successfully", "favicon": settings.favicon}
