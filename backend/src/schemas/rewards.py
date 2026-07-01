from pydantic import BaseModel, Field


class UseReferralRequest(BaseModel):
    referral_code: str = Field(..., min_length=6, max_length=20)


class RedeemRewardRequest(BaseModel):
    points: int = Field(..., gt=0)
    reward_type: str = Field(..., pattern=r'^(AIRTIME|WALLET_CREDIT|DISCOUNT_CODE|UTILITY_BILL)$')
    provider: str | None = None
    phone: str | None = None
    utility_type: str | None = None
    account_number: str | None = None


class RewardsResponse(BaseModel):
    total_points: int
    current_tier: dict | None
    next_tier: dict | None
    recent_transactions: list[dict]


class TiersResponse(BaseModel):
    tiers: list[dict]


class ReferralsResponse(BaseModel):
    referral_code: str
    referral_link: str
    total_referrals: int
    completed_referrals: int
    pending_referrals: int
    referral_earnings: int
    referrals: list[dict]


class RedemptionHistoryResponse(BaseModel):
    redemptions: list[dict]
    pagination: dict
