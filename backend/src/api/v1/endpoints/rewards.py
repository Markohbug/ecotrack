import json
import secrets
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.config import settings
from src.database import get_db
from src.models.domain import User, Wallet
from src.models.domains.rewards import (
    Referral,
    RewardPoint,
    RewardRedemption,
    RewardTier,
)
from src.schemas.rewards import (
    RedeemRewardRequest,
    RedemptionHistoryResponse,
    ReferralsResponse,
    RewardsResponse,
    TiersResponse,
    UseReferralRequest,
)

router = APIRouter(prefix="/rewards", tags=["rewards"])

AIRTIME_PROVIDERS = [
    {"name": "MTN", "codes": ["mtn", "mtnng"]},
    {"name": "Airtel", "codes": ["airtel", "airtelng"]},
    {"name": "Glo", "codes": ["glo", "glong"]},
    {"name": "9mobile", "codes": ["9mobile", "etisalat"]},
]
UTILITY_TYPES = ["electricity", "water", "gas", "internet", "cable"]


def _generate_referral_code() -> str:
    chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "ECO" + "".join(secrets.choice(chars) for _ in range(6))


def _generate_discount_code() -> str:
    return f"ECO{secrets.token_hex(4).upper()}"


@router.get("")
async def get_user_rewards(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RewardsResponse:
    agg = await db.execute(
        select(func.coalesce(func.sum(RewardPoint.points), 0)).where(
            RewardPoint.user_id == current_user.id
        )
    )
    total_points = agg.scalar() or 0

    recent = await db.execute(
        select(RewardPoint)
        .where(RewardPoint.user_id == current_user.id)
        .order_by(RewardPoint.created_at.desc())
        .limit(10)
    )
    recent_txns = recent.scalars().all()

    tiers_result = await db.execute(
        select(RewardTier)
        .where(RewardTier.is_active == True)
        .order_by(RewardTier.min_points.asc())
    )
    tiers = tiers_result.scalars().all()

    current_tier = tiers[0] if tiers else None
    for tier in tiers:
        if total_points >= tier.min_points and (tier.max_points is None or total_points <= tier.max_points):
            current_tier = tier

    next_tier = None
    for tier in tiers:
        if tier.min_points > total_points:
            next_tier = tier
            break

    return RewardsResponse(
        total_points=total_points,
        current_tier={
            "name": current_tier.name,
            "cashback_percent": current_tier.cashback_percent,
            "icon": current_tier.icon,
            "color": current_tier.color,
            "description": current_tier.description,
        } if current_tier else None,
        next_tier={
            "name": next_tier.name,
            "points_needed": next_tier.min_points - total_points,
            "cashback_percent": next_tier.cashback_percent,
        } if next_tier else None,
        recent_transactions=[
            {
                "id": str(t.id),
                "points": t.points,
                "type": t.type,
                "description": t.description,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in recent_txns
        ],
    )


@router.get("/tiers")
async def get_reward_tiers(
    db: AsyncSession = Depends(get_db),
) -> TiersResponse:
    result = await db.execute(
        select(RewardTier)
        .where(RewardTier.is_active == True)
        .order_by(RewardTier.min_points.asc())
    )
    tiers = result.scalars().all()

    return TiersResponse(
        tiers=[
            {
                "id": str(t.id),
                "name": t.name,
                "min_points": t.min_points,
                "max_points": t.max_points,
                "cashback_percent": t.cashback_percent,
                "description": t.description,
                "icon": t.icon,
                "color": t.color,
            }
            for t in tiers
        ]
    )


@router.get("/referrals")
async def get_user_referrals(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferralsResponse:
    result = await db.execute(
        select(Referral).where(Referral.referrer_id == current_user.id)
    )
    referral = result.scalar_one_or_none()

    code = None
    if not referral:
        code = _generate_referral_code()
        referral = Referral(
            referrer_id=current_user.id,
            referral_code=code,
        )
        db.add(referral)
        current_user.referral_code = code
        db.add(current_user)
        await db.flush()
    else:
        code = referral.referral_code

    total_q = await db.execute(
        select(func.count()).select_from(Referral).where(Referral.referrer_id == current_user.id)
    )
    total_refs = total_q.scalar() or 0

    completed_q = await db.execute(
        select(func.count()).select_from(Referral).where(
            Referral.referrer_id == current_user.id,
            Referral.status == "COMPLETED",
        )
    )
    completed_refs = completed_q.scalar() or 0

    refs_result = await db.execute(
        select(Referral)
        .where(Referral.referrer_id == current_user.id)
        .order_by(Referral.created_at.desc())
    )
    refs = refs_result.scalars().all()

    earnings_agg = await db.execute(
        select(func.coalesce(func.sum(RewardPoint.points), 0)).where(
            RewardPoint.user_id == current_user.id,
            RewardPoint.type.in_(["REFERRAL_BONUS", "REFERRAL_SIGNUP"]),
        )
    )
    referral_earnings = earnings_agg.scalar() or 0

    return ReferralsResponse(
        referral_code=code,
        referral_link=f"{settings.CORS_ORIGINS.split(',')[0]}/register?ref={code}",
        total_referrals=total_refs,
        completed_referrals=completed_refs,
        pending_referrals=total_refs - completed_refs,
        referral_earnings=referral_earnings,
        referrals=[
            {
                "id": str(r.id),
                "status": r.status,
                "created_at": r.referred.created_at.isoformat() if r.referred and r.referred.created_at else r.created_at.isoformat() if r.created_at else None,
                "referred_user": {
                    "name": r.referred.name,
                    "joined_at": r.referred.created_at.isoformat() if r.referred and r.referred.created_at else None,
                } if r.referred else None,
            }
            for r in refs
        ],
    )


@router.post("/referrals/use")
async def use_referral_code(
    payload: UseReferralRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    existing = await db.execute(
        select(Referral).where(Referral.referred_id == current_user.id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="You have already used a referral code")

    result = await db.execute(
        select(Referral).where(
            Referral.referral_code == payload.referral_code,
            Referral.status == "PENDING",
        )
    )
    referral = result.scalar_one_or_none()
    if not referral:
        raise HTTPException(status_code=404, detail="Invalid referral code")

    if referral.referrer_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot use your own referral code")

    REFERRER_BONUS = 500
    REFERRED_BONUS = 200

    referral.referred_id = current_user.id
    referral.status = "COMPLETED"
    referral.completed_at = datetime.utcnow()
    db.add(referral)

    db.add(RewardPoint(
        user_id=referral.referrer_id,
        points=REFERRER_BONUS,
        type="REFERRAL_BONUS",
        source=str(referral.id),
        description=f"Bonus for referring {current_user.name}",
    ))

    db.add(RewardPoint(
        user_id=current_user.id,
        points=REFERRED_BONUS,
        type="REFERRAL_SIGNUP",
        source=str(referral.id),
        description="Welcome bonus for using referral code",
    ))

    referrer = await db.execute(
        select(User).where(User.id == referral.referrer_id)
    )
    referrer_user = referrer.scalar_one_or_none()

    await db.flush()

    return {
        "message": "Referral code applied successfully!",
        "bonus_points": REFERRED_BONUS,
        "referrer_name": referrer_user.name if referrer_user else "Unknown",
    }


@router.post("/redeem")
async def redeem_rewards(
    payload: RedeemRewardRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    agg = await db.execute(
        select(func.coalesce(func.sum(RewardPoint.points), 0)).where(
            RewardPoint.user_id == current_user.id
        )
    )
    total_points = agg.scalar() or 0

    if total_points < payload.points:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient points. Required: {payload.points}, Available: {total_points}",
        )

    reward_value = {}

    if payload.reward_type == "AIRTIME":
        provider_name = payload.provider
        phone = payload.phone
        valid_provider = None
        for p in AIRTIME_PROVIDERS:
            if provider_name and provider_name.lower() in p["codes"]:
                valid_provider = p
                break
        if not valid_provider:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid provider. Valid: {[p['name'] for p in AIRTIME_PROVIDERS]}",
            )
        if not phone:
            raise HTTPException(status_code=400, detail="Phone number required for airtime")
        reward_value = {
            "provider": valid_provider["name"],
            "phone": phone,
            "amount": payload.points * 0.5,
        }

    elif payload.reward_type == "WALLET_CREDIT":
        reward_value = {"amount": payload.points}

    elif payload.reward_type == "DISCOUNT_CODE":
        discount_percent = min((payload.points // 100) * 2, 50)
        reward_value = {
            "code": _generate_discount_code(),
            "discount_percent": discount_percent,
            "expires_at": datetime.utcnow().isoformat(),
        }

    elif payload.reward_type == "UTILITY_BILL":
        utility_type = payload.utility_type
        account_number = payload.account_number
        if not utility_type or utility_type not in UTILITY_TYPES:
            raise HTTPException(status_code=400, detail=f"Invalid utility type. Valid: {UTILITY_TYPES}")
        reward_value = {
            "utility_type": utility_type,
            "account_number": account_number,
            "amount": payload.points,
        }
    else:
        raise HTTPException(status_code=400, detail="Invalid reward type")

    redemption = RewardRedemption(
        user_id=current_user.id,
        points=payload.points,
        reward_type=payload.reward_type,
        reward_value=json.dumps(reward_value),
    )
    db.add(redemption)
    await db.flush()

    db.add(RewardPoint(
        user_id=current_user.id,
        points=-payload.points,
        type="REDEMPTION",
        source=str(redemption.id),
        description=f"Redeemed for {payload.reward_type}",
    ))

    if payload.reward_type == "WALLET_CREDIT":
        wallet_result = await db.execute(
            select(Wallet).where(Wallet.user_id == current_user.id)
        )
        wallet = wallet_result.scalar_one_or_none()
        if wallet:
            wallet.balance += payload.points
            db.add(wallet)
        else:
            wallet = Wallet(user_id=current_user.id, balance=payload.points)
            db.add(wallet)

        redemption.status = "COMPLETED"
        db.add(redemption)

    await db.flush()

    return {
        "message": "Redemption request submitted",
        "redemption": {
            "id": str(redemption.id),
            "points": redemption.points,
            "reward_type": redemption.reward_type,
            "reward_value": reward_value,
            "status": redemption.status,
        },
    }


@router.get("/redemptions")
async def get_redemption_history(
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RedemptionHistoryResponse:
    where = [RewardRedemption.user_id == current_user.id]
    if status:
        where.append(RewardRedemption.status == status)

    skip = (page - 1) * limit

    total_q = await db.execute(
        select(func.count()).select_from(RewardRedemption).where(*where)
    )
    total = total_q.scalar() or 0

    result = await db.execute(
        select(RewardRedemption)
        .where(*where)
        .order_by(RewardRedemption.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    redemptions = result.scalars().all()

    return RedemptionHistoryResponse(
        redemptions=[
            {
                "id": str(r.id),
                "points": r.points,
                "reward_type": r.reward_type,
                "reward_value": json.loads(r.reward_value) if r.reward_value else {},
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "processed_at": r.processed_at.isoformat() if r.processed_at else None,
            }
            for r in redemptions
        ],
        pagination={
            "total": total,
            "page": page,
            "limit": limit,
            "pages": max(1, (total + limit - 1) // limit),
        },
    )
