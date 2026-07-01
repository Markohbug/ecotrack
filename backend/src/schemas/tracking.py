from pydantic import BaseModel, Field


class UpdateLocationSchema(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy: float | None = Field(None, ge=0)
    heading: float | None = Field(None, ge=0, le=360)
    speed: float | None = Field(None, ge=0)


class CollectorLocationResponse(BaseModel):
    collector: dict


class RouteResponse(BaseModel):
    origin: str
    destination: str
    distance: dict
    duration: dict
    route: list[dict]
