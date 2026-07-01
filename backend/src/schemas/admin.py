from pydantic import BaseModel


class DashboardStatsResponse(BaseModel):
    stats: dict
    recent_users: list[dict]
    waste_type_distribution: list[dict]


class RevenueAnalyticsResponse(BaseModel):
    total_revenue: float
    avg_transaction: float
    transaction_count: int
    daily_revenue: list[dict]


class PickupAnalyticsResponse(BaseModel):
    total_pickups: int
    completed_pickups: int
    daily_pickups: list[dict]
    status_distribution: list[dict]
    waste_type_distribution: list[dict]


class UserAnalyticsResponse(BaseModel):
    total_users: int
    active_users: int
    new_users_this_month: int
    avg_pickups_per_user: float
    user_growth_rate: float


class CollectorPerformanceResponse(BaseModel):
    total_collectors: int
    top_collectors: list[dict]
    avg_pickups_per_collector: float


class UsersListResponse(BaseModel):
    users: list[dict]
    pagination: dict


class UserStatusUpdateResponse(BaseModel):
    message: str
    user: dict
