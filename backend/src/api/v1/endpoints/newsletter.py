from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.models.domains.subscriber import Subscriber
from src.schemas.newsletter import NewsletterSubscribeRequest, NewsletterSubscribeResponse

router = APIRouter(prefix="/newsletter", tags=["newsletter"])


@router.post("/subscribe")
async def subscribe_newsletter(
    payload: NewsletterSubscribeRequest,
    db: AsyncSession = Depends(get_db),
) -> NewsletterSubscribeResponse:
    existing = await db.execute(
        select(Subscriber).where(Subscriber.email == payload.email)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already subscribed",
        )

    subscriber = Subscriber(name=payload.name, email=payload.email)
    db.add(subscriber)
    await db.flush()

    return NewsletterSubscribeResponse(
        message="Successfully subscribed to the newsletter",
    )
