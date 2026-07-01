from datetime import datetime

from pydantic import BaseModel, Field


class CreatePickupRequest(BaseModel):
    waste_type: str = Field(..., pattern=r'^(ORGANIC|PLASTIC|PAPER|METAL|GLASS|ELECTRONIC|TEXTILE|HAZARDOUS|MIXED|BULKY)$')
    weight_kg: float = Field(..., gt=0, le=1000)
    address: str = Field(..., min_length=5)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    scheduled_for: str  # ISO datetime string
    notes: str | None = Field(None, max_length=500)


class UpdatePickupRequest(BaseModel):
    status: str | None = Field(None, pattern=r'^(PENDING|ASSIGNED|COLLECTED|COMPLETED|CANCELLED|FAILED)$')
    notes: str | None = Field(None, max_length=500)
    actual_price: float | None = Field(None, ge=0)


class PickupResponse(BaseModel):
    id: str
    user_id: str
    collector_id: str | None
    waste_type: str
    weight_kg: float
    address: str
    latitude: float
    longitude: float
    scheduled_for: datetime
    status: str
    estimated_price: float
    actual_price: float | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    user: dict | None = None
    collector: dict | None = None

    model_config = {"from_attributes": True}


class PaginationInfo(BaseModel):
    total: int
    page: int
    limit: int
    pages: int


class PickupListResponse(BaseModel):
    pickup_requests: list[PickupResponse]
    pagination: PaginationInfo
