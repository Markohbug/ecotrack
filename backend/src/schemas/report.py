from datetime import datetime
from pydantic import BaseModel, Field


class WasteReportCreate(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    address: str | None = None
    waste_type: str = Field(..., min_length=1, max_length=50)
    weight_kg: float | None = Field(None, gt=0, le=10_000)
    image_urls: list[str] = []


class WasteReportResponse(BaseModel):
    id: str
    ai_validation_status: str
    waste_type: str
    weight_kg: float | None
    address: str | None
    latitude: float
    longitude: float
    image_urls: list
    ai_confidence_score: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


class HotspotCluster(BaseModel):
    cluster_geometry: dict
    report_count: int
    waste_types: list[str]
