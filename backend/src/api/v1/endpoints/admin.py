import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.analytics import Feedback
from src.models.domains.pickup import Payment, PickupRequest

router = APIRouter(prefix="/admin", tags=["admin"])


async def _require_admin(current_user: User) -> None:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")


@router.get("/dashboard/stats")
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    total_users_q = await db.execute(
        select(func.count()).select_from(User).where(User.role == "USER")
    )
    total_users = total_users_q.scalar() or 0

    total_collectors_q = await db.execute(
        select(func.count()).select_from(User).where(User.role == "COLLECTOR")
    )
    total_collectors = total_collectors_q.scalar() or 0

    total_pickups_q = await db.execute(
        select(func.count()).select_from(PickupRequest)
    )
    total_pickups = total_pickups_q.scalar() or 0

    completed_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(PickupRequest.status == "COMPLETED")
    )
    completed_pickups = completed_q.scalar() or 0

    pending_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(
            PickupRequest.status.in_(["PENDING", "ASSIGNED"])
        )
    )
    pending_pickups = pending_q.scalar() or 0

    revenue_agg = await db.execute(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == "COMPLETED")
    )
    total_revenue = float(revenue_agg.scalar() or 0)

    recent_users_result = await db.execute(
        select(User)
        .where(User.role == "USER")
        .order_by(User.created_at.desc())
        .limit(5)
    )
    recent_users = recent_users_result.scalars().all()

    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    fourteen_days_ago = datetime.utcnow() - timedelta(days=14)

    last_week_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(
            PickupRequest.created_at >= seven_days_ago
        )
    )
    last_week_pickups = last_week_q.scalar() or 0

    two_weeks_q = await db.execute(
        select(func.count()).select_from(PickupRequest).where(
            PickupRequest.created_at >= fourteen_days_ago,
            PickupRequest.created_at < seven_days_ago,
        )
    )
    two_weeks_ago_pickups = two_weeks_q.scalar() or 0

    pickup_growth = (
        ((last_week_pickups - two_weeks_ago_pickups) / two_weeks_ago_pickups) * 100
        if two_weeks_ago_pickups > 0 else 0
    )

    waste_dist_result = await db.execute(
        select(PickupRequest.waste_type, func.count().label("count"))
        .group_by(PickupRequest.waste_type)
    )
    waste_dist = waste_dist_result.all()

    completion_rate = (completed_pickups / total_pickups * 100) if total_pickups > 0 else 0

    return {
        "stats": {
            "total_users": total_users,
            "total_collectors": total_collectors,
            "total_pickups": total_pickups,
            "completed_pickups": completed_pickups,
            "pending_pickups": pending_pickups,
            "total_revenue": total_revenue,
            "completion_rate": round(completion_rate, 1),
            "pickup_growth": round(pickup_growth, 1),
        },
        "recent_users": [
            {
                "id": str(u.id),
                "name": u.name,
                "email": u.email,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in recent_users
        ],
        "waste_type_distribution": [
            {"type": row.waste_type, "count": row.count}
            for row in waste_dist
        ],
    }


@router.get("/analytics/revenue")
async def get_revenue_analytics(
    period: int = Query(30, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    start_date = datetime.utcnow() - timedelta(days=period)

    result = await db.execute(
        select(Payment)
        .where(
            Payment.status == "COMPLETED",
            Payment.created_at >= start_date,
        )
        .order_by(Payment.created_at.asc())
    )
    payments = result.scalars().all()

    daily: dict[str, float] = {}
    for p in payments:
        date_key = p.created_at.strftime("%Y-%m-%d")
        daily[date_key] = daily.get(date_key, 0) + p.amount

    total = sum(p.amount for p in payments)
    avg = total / len(payments) if payments else 0

    return {
        "total_revenue": total,
        "avg_transaction": round(avg, 2),
        "transaction_count": len(payments),
        "daily_revenue": [{"date": d, "amount": a} for d, a in sorted(daily.items())],
    }


@router.get("/analytics/pickups")
async def get_pickup_analytics(
    period: int = Query(30, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    start_date = datetime.utcnow() - timedelta(days=period)

    result = await db.execute(
        select(PickupRequest)
        .where(PickupRequest.created_at >= start_date)
        .order_by(PickupRequest.created_at.asc())
    )
    pickups = result.scalars().all()

    daily: dict[str, dict] = {}
    for p in pickups:
        date_key = p.created_at.strftime("%Y-%m-%d")
        if date_key not in daily:
            daily[date_key] = {"total": 0, "completed": 0}
        daily[date_key]["total"] += 1
        if p.status == "COMPLETED":
            daily[date_key]["completed"] += 1

    status_dist = await db.execute(
        select(PickupRequest.status, func.count().label("count"))
        .where(PickupRequest.created_at >= start_date)
        .group_by(PickupRequest.status)
    )
    status_rows = status_dist.all()

    waste_dist = await db.execute(
        select(PickupRequest.waste_type, func.count().label("count"))
        .where(PickupRequest.created_at >= start_date)
        .group_by(PickupRequest.waste_type)
    )
    waste_rows = waste_dist.all()

    completed = sum(1 for p in pickups if p.status == "COMPLETED")

    return {
        "total_pickups": len(pickups),
        "completed_pickups": completed,
        "daily_pickups": [{"date": d, **v} for d, v in sorted(daily.items())],
        "status_distribution": [{"status": r.status, "count": r.count} for r in status_rows],
        "waste_type_distribution": [{"type": r.waste_type, "count": r.count} for r in waste_rows],
    }


@router.get("/analytics/users")
async def get_user_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    thirty_days_ago = datetime.utcnow() - timedelta(days=30)

    result = await db.execute(
        select(User).where(User.role == "USER")
    )
    users = result.scalars().all()

    active_count = 0
    new_this_month = 0
    total_pickups = 0

    for u in users:
        if u.created_at and u.created_at >= thirty_days_ago:
            new_this_month += 1

        pickup_result = await db.execute(
            select(func.count()).select_from(PickupRequest).where(
                PickupRequest.user_id == u.id,
                PickupRequest.created_at >= thirty_days_ago,
            )
        )
        recent_count = pickup_result.scalar() or 0
        if recent_count > 0:
            active_count += 1

        total_count_q = await db.execute(
            select(func.count()).select_from(PickupRequest).where(PickupRequest.user_id == u.id)
        )
        total_pickups += total_count_q.scalar() or 0

    avg_pickups = total_pickups / len(users) if users else 0
    growth_rate = (new_this_month / len(users) * 100) if users else 0

    return {
        "total_users": len(users),
        "active_users": active_count,
        "new_users_this_month": new_this_month,
        "avg_pickups_per_user": round(avg_pickups, 1),
        "user_growth_rate": round(growth_rate, 1),
    }


@router.get("/analytics/collectors")
async def get_collector_performance(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    result = await db.execute(
        select(User).where(User.role == "COLLECTOR")
    )
    collectors = result.scalars().all()

    stats = []
    for c in collectors:
        completed_q = await db.execute(
            select(PickupRequest).where(
                PickupRequest.collector_id == c.id,
                PickupRequest.status == "COMPLETED",
            )
        )
        completed = completed_q.scalars().all()
        total = sum(p.actual_price or 0 for p in completed)

        stats.append({
            "id": str(c.id),
            "name": c.name,
            "email": c.email,
            "completed_pickups": len(completed),
            "total_earnings": total,
            "avg_rating": 4.5,
        })

    stats.sort(key=lambda x: x["completed_pickups"], reverse=True)
    avg = sum(s["completed_pickups"] for s in stats) / len(stats) if stats else 0

    return {
        "total_collectors": len(collectors),
        "top_collectors": stats[:10],
        "avg_pickups_per_collector": round(avg, 1),
    }


@router.get("/users")
async def get_all_users(
    role: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    where = []
    if role:
        where.append(User.role == role)
    if search:
        where.append(
            (User.name.ilike(f"%{search}%")) | (User.email.ilike(f"%{search}%"))
        )

    skip = (page - 1) * limit

    total_q = await db.execute(
        select(func.count()).select_from(User).where(*where)
    )
    total = total_q.scalar() or 0

    result = await db.execute(
        select(User)
        .where(*where)
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    users = result.scalars().all()

    return {
        "users": [
            {
                "id": str(u.id),
                "email": u.email,
                "name": u.name,
                "phone": u.phone,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
        "pagination": {
            "total": total,
            "page": page,
            "limit": limit,
            "pages": max(1, (total + limit - 1) // limit),
        },
    }


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: uuid.UUID,
    is_active: bool,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_admin(current_user)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = is_active
    db.add(user)
    await db.flush()

    return {
        "message": f"User {'activated' if is_active else 'deactivated'} successfully",
        "user": {
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "is_active": user.is_active,
        },
    }
