from pydantic import BaseModel


class UpdateSettingsRequest(BaseModel):
    site_name: str | None = None
    tagline: str | None = None
    description: str | None = None
    keywords: str | None = None
    author: str | None = None
    og_image: str | None = None
    favicon: str | None = None
    logo: str | None = None
    logo_alt: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    contact_address: str | None = None
    social_facebook: str | None = None
    social_twitter: str | None = None
    social_instagram: str | None = None
    social_linkedin: str | None = None
    analytics_code: str | None = None


class UploadLogoRequest(BaseModel):
    logo: str
