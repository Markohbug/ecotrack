import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.content import LandingPageFeature
from src.schemas.feature import (
    ActiveFeaturesResponse,
    AllFeaturesResponse,
    CreateFeatureRequest,
    FeatureMessageResponse,
    ReorderFeaturesRequest,
    UpdateFeatureRequest,
)

router = APIRouter(prefix="/features", tags=["features"])


@router.get("/active")
async def get_active_features(
    audience: str = Query("ALL"),
    db: AsyncSession = Depends(get_db),
) -> ActiveFeaturesResponse:
    now = datetime.utcnow()
    result = await db.execute(
        select(LandingPageFeature)
        .where(
            LandingPageFeature.is_active == True,
            (LandingPageFeature.start_date == None) | (LandingPageFeature.start_date <= now),
            (LandingPageFeature.end_date == None) | (LandingPageFeature.end_date >= now),
        )
        .order_by(LandingPageFeature.display_order.asc())
    )
    features = result.scalars().all()

    filtered = [f for f in features if f.target_audience in ("ALL", audience)]

    if filtered:
        ids = [f.id for f in filtered]
        await db.execute(
            select(LandingPageFeature).where(LandingPageFeature.id.in_(ids))
        )

    return ActiveFeaturesResponse(
        features=[
            {
                "id": str(f.id),
                "title": f.title,
                "subtitle": f.subtitle,
                "description": f.description,
                "icon": f.icon,
                "link": f.link,
                "link_text": f.link_text,
                "image_url": f.image_url,
                "badge": f.badge,
                "badge_color": f.badge_color,
                "display_order": f.display_order,
                "target_audience": f.target_audience,
            }
            for f in filtered
        ]
    )


@router.get("/{feature_id}/click")
async def record_feature_click(
    feature_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(LandingPageFeature).where(LandingPageFeature.id == feature_id)
    )
    feature = result.scalar_one_or_none()
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")

    feature.click_count += 1
    db.add(feature)
    await db.flush()

    return {"success": True}


@router.get("")
async def get_all_features(
    is_active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AllFeaturesResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    where = []
    if is_active is not None:
        where.append(LandingPageFeature.is_active == is_active)

    skip = (page - 1) * limit

    total_q = await db.execute(
        select(func.count()).select_from(LandingPageFeature).where(*where)
    )
    total = total_q.scalar() or 0

    result = await db.execute(
        select(LandingPageFeature)
        .where(*where)
        .order_by(LandingPageFeature.display_order.asc(), LandingPageFeature.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    features = result.scalars().all()

    return AllFeaturesResponse(
        features=[
            {
                "id": str(f.id),
                "title": f.title,
                "subtitle": f.subtitle,
                "description": f.description,
                "icon": f.icon,
                "link": f.link,
                "link_text": f.link_text,
                "image_url": f.image_url,
                "badge": f.badge,
                "badge_color": f.badge_color,
                "display_order": f.display_order,
                "target_audience": f.target_audience,
                "is_active": f.is_active,
                "start_date": f.start_date.isoformat() if f.start_date else None,
                "end_date": f.end_date.isoformat() if f.end_date else None,
                "click_count": f.click_count,
                "view_count": f.view_count,
                "click_rate": f"{((f.click_count / f.view_count) * 100):.2f}" if f.view_count > 0 else "0.00",
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in features
        ],
        pagination={
            "total": total,
            "page": page,
            "limit": limit,
            "pages": max(1, (total + limit - 1) // limit),
        },
    )


@router.post("", status_code=201)
async def create_feature(
    payload: CreateFeatureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeatureMessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    feature = LandingPageFeature(
        title=payload.title,
        subtitle=payload.subtitle,
        description=payload.description,
        icon=payload.icon,
        link=payload.link,
        link_text=payload.link_text,
        image_url=payload.image_url,
        badge=payload.badge,
        badge_color=payload.badge_color,
        display_order=payload.display_order,
        target_audience=payload.target_audience,
        start_date=datetime.fromisoformat(payload.start_date) if payload.start_date else None,
        end_date=datetime.fromisoformat(payload.end_date) if payload.end_date else None,
    )
    db.add(feature)
    await db.flush()
    await db.refresh(feature)

    return FeatureMessageResponse(
        message="Feature created successfully",
        feature={"id": str(feature.id), **payload.model_dump(exclude_unset=True)},
    )


@router.patch("/{feature_id}")
async def update_feature(
    feature_id: uuid.UUID,
    payload: UpdateFeatureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeatureMessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(
        select(LandingPageFeature).where(LandingPageFeature.id == feature_id)
    )
    feature = result.scalar_one_or_none()
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")

    update_data = payload.model_dump(exclude_unset=True)
    if payload.start_date:
        update_data["start_date"] = datetime.fromisoformat(payload.start_date)
    if payload.end_date:
        update_data["end_date"] = datetime.fromisoformat(payload.end_date)

    for field, value in update_data.items():
        setattr(feature, field, value)
    db.add(feature)
    await db.flush()

    return FeatureMessageResponse(
        message="Feature updated successfully",
        feature={"id": str(feature.id)},
    )


@router.patch("/{feature_id}/toggle")
async def toggle_feature_status(
    feature_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeatureMessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(
        select(LandingPageFeature).where(LandingPageFeature.id == feature_id)
    )
    feature = result.scalar_one_or_none()
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")

    feature.is_active = not feature.is_active
    db.add(feature)
    await db.flush()

    return FeatureMessageResponse(
        message=f"Feature {'activated' if feature.is_active else 'deactivated'}",
        feature={"id": str(feature.id), "is_active": feature.is_active},
    )


@router.delete("/{feature_id}")
async def delete_feature(
    feature_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeatureMessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(
        select(LandingPageFeature).where(LandingPageFeature.id == feature_id)
    )
    feature = result.scalar_one_or_none()
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")

    await db.delete(feature)
    await db.flush()

    return FeatureMessageResponse(message="Feature deleted successfully")


@router.post("/reorder")
async def reorder_features(
    payload: ReorderFeaturesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    for item in payload.features:
        result = await db.execute(
            select(LandingPageFeature).where(LandingPageFeature.id == uuid.UUID(item["id"]))
        )
        feature = result.scalar_one_or_none()
        if feature:
            feature.display_order = item["display_order"]
            db.add(feature)

    await db.flush()

    return {"message": "Features reordered successfully"}


@router.post("/{feature_id}/duplicate", status_code=201)
async def duplicate_feature(
    feature_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeatureMessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(
        select(LandingPageFeature).where(LandingPageFeature.id == feature_id)
    )
    feature = result.scalar_one_or_none()
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")

    dup = LandingPageFeature(
        title=f"{feature.title} (Copy)",
        subtitle=feature.subtitle,
        description=feature.description,
        icon=feature.icon,
        link=feature.link,
        link_text=feature.link_text,
        image_url=feature.image_url,
        badge=feature.badge,
        badge_color=feature.badge_color,
        display_order=feature.display_order + 1,
        target_audience=feature.target_audience,
        is_active=False,
    )
    db.add(dup)
    await db.flush()
    await db.refresh(dup)

    return FeatureMessageResponse(
        message="Feature duplicated successfully",
        feature={"id": str(dup.id), "title": dup.title},
    )
