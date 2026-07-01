from pydantic import BaseModel


class CollectorStatsResponse(BaseModel):
    active_pickups: int
    completed_today: int
    earnings: float
