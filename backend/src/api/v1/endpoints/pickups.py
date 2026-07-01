import math
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.pickup import PickupRequest
from src.services.notification_service import notify_pickup_assigned, notify_pickup_completed
from src.schemas.pickup import (
    CreatePickupRequest,
    PaginationInfo,
    PickupListResponse,
    PickupResponse,
    UpdatePickupRequest,
)

router = APIRouter(prefix="/pickups", tags=["pickups"])


PRICE_PER_KG: dict[str, float] = {
    "ORGANIC": 50,
    "PLASTIC": 100,
    "PAPER": 30,
    "METAL": 150,
    "GLASS": 80,
    "ELECTRONIC": 200,
    "TEXTILE": 40,
    "HAZARDOUS": 500,
    "MIXED": 75,
    "BULKY": 200,
}

FINAL_STATUSES = {"COMPLETED", "CANCELLED", "FAILED"}
ASSIGNABLE_STATUSES = {"ASSIGNED", "COLLECTED", "COMPLETED"}


def _pickup_to_dict(pickup: PickupRequest, include_user: bool = True, include_collector: bool = True) -> dict:
    d = {
        "id": str(pickup.id),
        "user_id": str(pickup.user_id),
        "collector_id": str(pickup.collector_id) if pickup.collector_id else None,
        "waste_type": pickup.waste_type,
        "weight_kg": pickup.weight_kg,
        "address": pickup.address,
        "latitude": pickup.latitude,
        "longitude": pickup.longitude,
        "scheduled_for": pickup.scheduled_for.isoformat() if pickup.scheduled_for else None,
        "status": pickup.status,
        "estimated_price": pickup.estimated_price,
        "actual_price": pickup.actual_price,
        "notes": pickup.notes,
        "created_at": pickup.created_at.isoformat() if pickup.created_at else None,
        "updated_at": pickup.updated_at.isoformat() if pickup.updated_at else None,
    }
    if include_user and hasattr(pickup, 'user') and pickup.user:
        d["user"] = {"id": str(pickup.user.id), "name": pickup.user.name, "phone": pickup.user.phone}
    if include_collector and hasattr(pickup, 'collector') and pickup.collector:
        d["collector"] = {"id": str(pickup.collector.id), "name": pickup.collector.name, "phone": pickup.collector.phone}
    return d


@router.post("", status_code=201)
async def create_pickup(
    payload: CreatePickupRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    price_per_kg = PRICE_PER_KG.get(payload.waste_type, 50)
    estimated_price = payload.weight_kg * price_per_kg

    pickup = PickupRequest(
        user_id=current_user.id,
        waste_type=payload.waste_type,
        weight_kg=payload.weight_kg,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        scheduled_for=datetime.fromisoformat(payload.scheduled_for),
        estimated_price=estimated_price,
        notes=payload.notes,
    )
    db.add(pickup)
    await db.flush()
    await db.refresh(pickup, ["user"])

    return {
        "message": "Pickup request created successfully",
        "pickup_request": _pickup_to_dict(pickup),
    }


@router.get("")
async def get_user_pickups(
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PickupListResponse:
    where = [PickupRequest.user_id == current_user.id]
    if status:
        where.append(PickupRequest.status == status)

    skip = (page - 1) * limit

    total_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(*where)
    )
    total = total_q.scalar() or 0

    result = await db.execute(
        select(PickupRequest)
        .where(*where)
        .order_by(PickupRequest.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    pickups = result.scalars().all()

    return PickupListResponse(
        pickup_requests=[_pickup_to_dict(p) for p in pickups],
        pagination=PaginationInfo(
            total=total,
            page=page,
            limit=limit,
            pages=max(1, math.ceil(total / limit)),
        ),
    )


@router.get("/all")
async def get_all_pickups(
    status: str | None = Query(None),
    waste_type: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PickupListResponse:
    if current_user.role == "USER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized",
        )

    where = []
    if status:
        where.append(PickupRequest.status == status)
    if waste_type:
        where.append(PickupRequest.waste_type == waste_type)
    if current_user.role == "COLLECTOR":
        where.append(
            (PickupRequest.collector_id == None) | (PickupRequest.collector_id == current_user.id)
        )

    skip = (page - 1) * limit

    total_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(*where)
    )
    total = total_q.scalar() or 0

    result = await db.execute(
        select(PickupRequest)
        .where(*where)
        .order_by(PickupRequest.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    pickups = result.scalars().all()

    return PickupListResponse(
        pickup_requests=[_pickup_to_dict(p) for p in pickups],
        pagination=PaginationInfo(
            total=total,
            page=page,
            limit=limit,
            pages=max(1, math.ceil(total / limit)),
        ),
    )


@router.get("/{pickup_id}")
async def get_pickup_by_id(
    pickup_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(PickupRequest).where(PickupRequest.id == pickup_id)
    )
    pickup = result.scalar_one_or_none()
    if not pickup:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pickup request not found",
        )

    if (pickup.user_id != current_user.id
            and pickup.collector_id != current_user.id
            and current_user.role != "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized",
        )

    return {"pickup_request": _pickup_to_dict(pickup)}


@router.patch("/{pickup_id}")
async def update_pickup(
    pickup_id: uuid.UUID,
    payload: UpdatePickupRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(PickupRequest).where(PickupRequest.id == pickup_id)
    )
    pickup = result.scalar_one_or_none()
    if not pickup:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pickup request not found",
        )

    can_update = False
    if current_user.role == "ADMIN":
        can_update = True
    elif payload.status in ASSIGNABLE_STATUSES:
        can_update = pickup.user_id != current_user.id
    else:
        can_update = pickup.user_id == current_user.id and pickup.status == "PENDING"

    if not can_update:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized to update this request",
        )

    if pickup.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot update request with status: {pickup.status}",
        )

    old_status = pickup.status
    update_data = payload.model_dump(exclude_unset=True)
    if payload.status == "ASSIGNED" and current_user.role == "COLLECTOR":
        update_data["collector_id"] = current_user.id

    for field, value in update_data.items():
        setattr(pickup, field, value)

    db.add(pickup)
    await db.flush()
    await db.refresh(pickup)

    if "status" in update_data and pickup.status != old_status:
        if pickup.status == "ASSIGNED":
            collector_name = current_user.name if current_user.role == "COLLECTOR" else "A collector"
            await notify_pickup_assigned(db, pickup.user_id, pickup.id, collector_name)
        elif pickup.status == "COMPLETED":
            await notify_pickup_completed(db, pickup.user_id, pickup.id)

    return {
        "message": "Pickup request updated successfully",
        "pickup_request": _pickup_to_dict(pickup),
    }

