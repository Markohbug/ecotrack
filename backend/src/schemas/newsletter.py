from pydantic import BaseModel


class NewsletterSubscribeRequest(BaseModel):
    name: str
    email: str


class NewsletterSubscribeResponse(BaseModel):
    message: str
