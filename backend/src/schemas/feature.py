from pydantic import BaseModel, Field


class CreateFeatureRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    subtitle: str | None = Field(None, max_length=100)
    description: str = Field(..., min_length=10, max_length=500)
    icon: str | None = None
    link: str | None = None
    link_text: str | None = Field(None, max_length=30)
    image_url: str | None = None
    badge: str | None = Field(None, max_length=20)
    badge_color: str | None = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    display_order: int = 0
    target_audience: str = "ALL"
    start_date: str | None = None
    end_date: str | None = None


class UpdateFeatureRequest(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=100)
    subtitle: str | None = Field(None, max_length=100)
    description: str | None = Field(None, min_length=10, max_length=500)
    icon: str | None = None
    link: str | None = None
    link_text: str | None = Field(None, max_length=30)
    image_url: str | None = None
    badge: str | None = Field(None, max_length=20)
    badge_color: str | None = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    display_order: int | None = None
    target_audience: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class ReorderFeaturesRequest(BaseModel):
    features: list[dict]


class FeatureMessageResponse(BaseModel):
    message: str
    feature: dict | None = None


class ActiveFeaturesResponse(BaseModel):
    features: list[dict]


class AllFeaturesResponse(BaseModel):
    features: list[dict]
    pagination: dict | None = None
