from pydantic import BaseModel


class PublicStatsResponse(BaseModel):
    co2_saved: str
    total_pickups: str
    active_collectors: str
    happy_users: str
