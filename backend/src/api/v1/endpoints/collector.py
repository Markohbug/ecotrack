from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.pickup import PickupRequest
from src.schemas.collector import CollectorStatsResponse

router = APIRouter(prefix="/collector", tags=["collector"])


@router.get("/stats")
async def get_collector_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CollectorStatsResponse:
    if current_user.role != "COLLECTOR":
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only collectors can access this endpoint")

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    active_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(
            PickupRequest.collector_id == current_user.id,
            PickupRequest.status.in_(["ASSIGNED", "COLLECTED"]),
        )
    )
    active_pickups = active_q.scalar() or 0

    completed_today_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(
            PickupRequest.collector_id == current_user.id,
            PickupRequest.status == "COMPLETED",
            PickupRequest.updated_at >= today_start,
        )
    )
    completed_today = completed_today_q.scalar() or 0

    earnings_q = await db.execute(
        select(func.coalesce(func.sum(PickupRequest.actual_price), 0)).where(
            PickupRequest.collector_id == current_user.id,
            PickupRequest.status == "COMPLETED",
        )
    )
    earnings = float(earnings_q.scalar() or 0)

    return CollectorStatsResponse(
        active_pickups=active_pickups,
        completed_today=completed_today,
        earnings=earnings,
    )
