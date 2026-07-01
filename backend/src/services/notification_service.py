import asyncio
import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.models.domains.notification import DeviceToken, Notification

logger = logging.getLogger(__name__)

_firebase_app = None


def _get_firebase_app():
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app if _firebase_app is not False else None

    if not settings.FIREBASE_PROJECT_ID or "your-firebase-project-id" in (settings.FIREBASE_PROJECT_ID or ""):
        logger.warning("Firebase not configured — push notifications disabled")
        _firebase_app = False
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials

        cred = credentials.Certificate({
            "type": "service_account",
            "project_id": settings.FIREBASE_PROJECT_ID,
            "client_email": settings.FIREBASE_CLIENT_EMAIL,
            "private_key": settings.FIREBASE_PRIVATE_KEY,
            "token_uri": "https://oauth2.googleapis.com/token",
        })
        _firebase_app = firebase_admin.initialize_app(cred)
        logger.info("Firebase initialized successfully")
        return _firebase_app
    except Exception as e:
        logger.error("Failed to initialize Firebase: %s", e)
        _firebase_app = False
        return None


async def send_push_notification(
    db: AsyncSession,
    user_id: Any,
    title: str,
    body: str,
    type: str = "SYSTEM",
    data: dict[str, Any] | None = None,
) -> None:
    notif = Notification(
        user_id=user_id,
        title=title,
        body=body,
        type=type,
        data=json.dumps(data) if data else None,
    )
    db.add(notif)

    result = await db.execute(
        select(DeviceToken).where(DeviceToken.user_id == user_id)
    )
    tokens = result.scalars().all()

    if not tokens:
        return

    app = _get_firebase_app()
    if app is None:
        return

    from firebase_admin import messaging

    for dt in tokens:
        try:
            message = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                token=dt.token,
                data={k: str(v) for k, v in (data or {}).items()},
            )
            await asyncio.to_thread(messaging.send, message, app=app)
        except Exception as e:
            logger.warning("FCM send failed for token %s: %s", dt.token[:20], e)


async def notify_pickup_assigned(
    db: AsyncSession, user_id: Any, pickup_id: Any, collector_name: str
) -> None:
    await send_push_notification(
        db,
        user_id,
        "Collector Assigned!",
        f"{collector_name} has been assigned to your pickup request.",
        type="PICKUP_ASSIGNED",
        data={"pickup_id": str(pickup_id)},
    )


async def notify_pickup_completed(
    db: AsyncSession, user_id: Any, pickup_id: Any
) -> None:
    await send_push_notification(
        db,
        user_id,
        "Pickup Completed",
        "Your waste has been collected successfully. Thank you for using EcoTrack!",
        type="PICKUP_COMPLETED",
        data={"pickup_id": str(pickup_id)},
    )


async def notify_payment_received(
    db: AsyncSession, user_id: Any, amount: float
) -> None:
    await send_push_notification(
        db,
        user_id,
        "Payment Received",
        f"Your payment of ₦{amount:,.2f} has been processed successfully.",
        type="PAYMENT_RECEIVED",
        data={"amount": str(amount)},
    )


async def notify_wallet_topup(
    db: AsyncSession, user_id: Any, amount: float
) -> None:
    await send_push_notification(
        db,
        user_id,
        "Wallet Top-Up",
        f"Your wallet has been credited with ₦{amount:,.2f}.",
        type="PAYMENT_RECEIVED",
        data={"amount": str(amount)},
    )
