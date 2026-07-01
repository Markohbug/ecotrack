from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.models.domain import User
from src.models.domains.pickup import PickupRequest
from src.schemas.public import PublicStatsResponse

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/stats")
async def get_public_stats(
    db: AsyncSession = Depends(get_db),
) -> PublicStatsResponse:
    total_pickups_q = await db.execute(
        select(func.count()).select_from(PickupRequest)
    )
    total_pickups = total_pickups_q.scalar() or 0

    active_collectors_q = await db.execute(
        select(func.count()).select_from(User).where(User.role == "COLLECTOR", User.is_active == True)
    )
    active_collectors = active_collectors_q.scalar() or 0

    total_users_q = await db.execute(
        select(func.count()).select_from(User).where(User.role == "USER")
    )
    total_users = total_users_q.scalar() or 0

    co2_estimate = total_pickups * 2.5

    return PublicStatsResponse(
        co2_saved=f"{int(co2_estimate):,}",
        total_pickups=f"{total_pickups:,}",
        active_collectors=f"{active_collectors:,}",
        happy_users=f"{total_users:,}",
    )
