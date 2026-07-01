import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.config import settings
from src.database import get_db
from src.models.domain import User, Wallet, WalletTransaction, update_wallet_balance
from src.models.domains.pickup import Payment, PickupRequest
from src.services.notification_service import notify_payment_received, notify_wallet_topup
from src.schemas.payment import (
    InitializePaymentRequest,
    PaystackWebhookResponse,
    PaymentHistoryResponse,
    PaymentInitResponse,
    VerifyPaymentRequest,
    WalletPayRequest,
    WalletPayResponse,
    WalletResponse,
    WalletTopUpRequest,
)

router = APIRouter(prefix="/payments", tags=["payments"])

PAYSTACK_BASE = "https://api.paystack.co"


def _generate_reference(prefix: str = "ECOT") -> str:
    return f"{prefix}-{int(datetime.utcnow().timestamp() * 1000)}-{secrets.token_hex(4).upper()}"


async def _paystack_post(path: str, data: dict) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{PAYSTACK_BASE}/{path}",
            json=data,
            headers={
                "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
                "Content-Type": "application/json",
            },
        )
        return resp.json()


async def _paystack_get(path: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{PAYSTACK_BASE}/{path}",
            headers={"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
        )
        return resp.json()


@router.post("/initialize")
async def initialize_payment(
    payload: InitializePaymentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentInitResponse:
    pickup_result = await db.execute(
        select(PickupRequest).where(
            PickupRequest.id == uuid.UUID(payload.pickup_id),
            PickupRequest.user_id == current_user.id,
        )
    )
    pickup = pickup_result.scalar_one_or_none()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found")
    if pickup.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(status_code=400, detail="Cannot pay for this pickup request")

    existing_payment = await db.execute(
        select(Payment).where(
            Payment.pickup_id == uuid.UUID(payload.pickup_id),
            Payment.status.in_(["PENDING", "PROCESSING"]),
        )
    )
    if existing_payment.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Payment already in progress for this pickup")

    reference = _generate_reference()

    payment = Payment(
        user_id=current_user.id,
        pickup_id=uuid.UUID(payload.pickup_id),
        amount=payload.amount,
        status="PENDING",
        method=payload.method,
        transaction_id=reference,
    )
    db.add(payment)
    await db.flush()

    paystack_resp = await _paystack_post("transaction/initialize", {
        "email": payload.email,
        "amount": round(payload.amount * 100),
        "reference": reference,
        "callback_url": f"{settings.CORS_ORIGINS.split(',')[0]}/payments/callback",
        "metadata": {
            "payment_id": str(payment.id),
            "user_id": str(current_user.id),
            "pickup_id": payload.pickup_id,
            "type": "pickup_payment",
        },
    })

    if not paystack_resp.get("status"):
        payment.status = "FAILED"
        db.add(payment)
        await db.flush()
        raise HTTPException(status_code=400, detail="Failed to initialize payment")

    return PaymentInitResponse(
        message="Payment initialized successfully",
        payment={
            "id": str(payment.id),
            "amount": payment.amount,
            "reference": payment.transaction_id,
            "authorization_url": (paystack_resp.get("data") or {}).get("authorization_url"),
        },
    )


@router.get("/verify")
async def verify_payment(
    reference: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(Payment).where(Payment.transaction_id == reference)
    )
    payment = result.scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    paystack_resp = await _paystack_get(f"transaction/verify/{reference}")

    if not paystack_resp.get("status") or (paystack_resp.get("data") or {}).get("status") != "success":
        payment.status = "FAILED"
        payment.gateway_response = json.dumps(paystack_resp)
        db.add(payment)
        await db.flush()
        raise HTTPException(status_code=400, detail="Payment verification failed")

    payment.status = "COMPLETED"
    payment.gateway_response = json.dumps(paystack_resp)
    db.add(payment)
    await db.flush()

    if payment.pickup_id:
        pickup = await db.execute(
            select(PickupRequest).where(PickupRequest.id == payment.pickup_id)
        )
        pickup_obj = pickup.scalar_one_or_none()
        if pickup_obj:
            pickup_obj.status = "ASSIGNED"
            pickup_obj.actual_price = payment.amount
            db.add(pickup_obj)
            await db.flush()

    return {
        "message": "Payment verified successfully",
        "payment": {
            "id": str(payment.id),
            "amount": payment.amount,
            "status": payment.status,
            "transaction_id": payment.transaction_id,
        },
    }


@router.post("/webhook/paystack")
async def paystack_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> PaystackWebhookResponse:
    body = await request.body()
    signature = request.headers.get("x-paystack-signature", "")

    expected_sig = hmac.new(
        (settings.PAYSTACK_SECRET_KEY or "").encode("utf-8"),
        body,
        hashlib.sha512,
    ).hexdigest()

    if not hmac.compare_digest(signature, expected_sig):
        raise HTTPException(status_code=401, detail="Invalid signature")

    event = json.loads(body)
    event_data = event.get("data", {})
    metadata = event_data.get("metadata", {})

    if event.get("event") == "charge.success":
        payment_type = metadata.get("type")
        payment_id_str = metadata.get("payment_id")

        if payment_type == "wallet_topup" and payment_id_str:
            wallet_result = await db.execute(
                select(Wallet).where(Wallet.user_id == uuid.UUID(metadata["user_id"]))
            )
            wallet = wallet_result.scalar_one_or_none()
            if wallet:
                amount = event_data.get("amount", 0) / 100
                wallet.balance += amount
                db.add(wallet)

                tx = WalletTransaction(
                    wallet_id=wallet.id,
                    amount=amount,
                    transaction_type="credit",
                    source="paystack_topup",
                    reference=event_data.get("reference", ""),
                )
                db.add(tx)

                await notify_wallet_topup(db, uuid.UUID(metadata["user_id"]), amount)

            pay_result = await db.execute(
                select(Payment).where(Payment.id == uuid.UUID(payment_id_str))
            )
            pay = pay_result.scalar_one_or_none()
            if pay:
                pay.status = "COMPLETED"
                pay.gateway_response = json.dumps(event)
                db.add(pay)

        elif payment_type == "pickup_payment" and payment_id_str:
            pay_result = await db.execute(
                select(Payment).where(Payment.id == uuid.UUID(payment_id_str))
            )
            pay = pay_result.scalar_one_or_none()
            if pay:
                pay.status = "COMPLETED"
                pay.gateway_response = json.dumps(event)
                db.add(pay)

                await notify_payment_received(db, uuid.UUID(metadata["user_id"]), float(pay.amount))

                if pay.pickup_id:
                    pickup = await db.execute(
                        select(PickupRequest).where(PickupRequest.id == pay.pickup_id)
                    )
                    pickup_obj = pickup.scalar_one_or_none()
                    if pickup_obj:
                        pickup_obj.status = "ASSIGNED"
                        db.add(pickup_obj)

        await db.flush()

    elif event.get("event") == "charge.failed" and payment_id_str:
        pay_result = await db.execute(
            select(Payment).where(Payment.id == uuid.UUID(payment_id_str))
        )
        pay = pay_result.scalar_one_or_none()
        if pay:
            pay.status = "FAILED"
            pay.gateway_response = json.dumps(event)
            db.add(pay)
            await db.flush()

    return PaystackWebhookResponse()


@router.post("/wallet/topup")
async def wallet_topup(
    payload: WalletTopUpRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentInitResponse:
    reference = _generate_reference("ECOT-WLT")

    payment = Payment(
        user_id=current_user.id,
        amount=payload.amount,
        status="PENDING",
        method=payload.method,
        transaction_id=reference,
    )
    db.add(payment)
    await db.flush()

    paystack_resp = await _paystack_post("transaction/initialize", {
        "email": payload.email,
        "amount": round(payload.amount * 100),
        "reference": reference,
        "callback_url": f"{settings.CORS_ORIGINS.split(',')[0]}/wallet/callback",
        "metadata": {
            "payment_id": str(payment.id),
            "user_id": str(current_user.id),
            "type": "wallet_topup",
        },
    })

    if not paystack_resp.get("status"):
        payment.status = "FAILED"
        db.add(payment)
        await db.flush()
        raise HTTPException(status_code=400, detail="Failed to initialize top-up")

    return PaymentInitResponse(
        message="Top-up initialized successfully",
        payment={
            "id": str(payment.id),
            "amount": payment.amount,
            "reference": payment.transaction_id,
            "authorization_url": (paystack_resp.get("data") or {}).get("authorization_url"),
        },
    )


@router.get("/wallet")
async def get_wallet(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WalletResponse:
    result = await db.execute(
        select(Wallet).where(Wallet.user_id == current_user.id)
    )
    wallet = result.scalar_one_or_none()
    if not wallet:
        wallet = Wallet(user_id=current_user.id)
        db.add(wallet)
        await db.flush()
        await db.refresh(wallet)

    return WalletResponse(
        id=str(wallet.id),
        user_id=str(wallet.user_id),
        balance=float(wallet.balance),
        currency=wallet.currency,
    )


@router.post("/wallet/pay")
async def pay_with_wallet(
    payload: WalletPayRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WalletPayResponse:
    wallet_result = await db.execute(
        select(Wallet).where(Wallet.user_id == current_user.id)
    )
    wallet = wallet_result.scalar_one_or_none()
    if not wallet:
        raise HTTPException(status_code=400, detail="Wallet not found")

    pickup_result = await db.execute(
        select(PickupRequest).where(
            PickupRequest.id == uuid.UUID(payload.pickup_id),
            PickupRequest.user_id == current_user.id,
        )
    )
    pickup = pickup_result.scalar_one_or_none()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup not found")
    if pickup.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(status_code=400, detail="Cannot pay for this pickup")
    if wallet.balance < pickup.estimated_price:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance. Required: {pickup.estimated_price}, Available: {float(wallet.balance)}",
        )

    payment = Payment(
        user_id=current_user.id,
        pickup_id=pickup.id,
        amount=pickup.estimated_price,
        status="COMPLETED",
        method="WALLET",
        transaction_id=f"ECOT-WLT-PAY-{int(datetime.utcnow().timestamp() * 1000)}",
    )
    db.add(payment)

    wallet.balance -= pickup.estimated_price
    db.add(wallet)

    pickup.status = "ASSIGNED"
    pickup.actual_price = pickup.estimated_price
    db.add(pickup)

    await db.flush()

    return WalletPayResponse(
        message="Payment successful",
        payment={
            "id": str(payment.id),
            "amount": payment.amount,
            "status": payment.status,
            "method": payment.method,
        },
        new_balance=float(wallet.balance),
    )


@router.get("/history")
async def get_payment_history(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentHistoryResponse:
    skip = (page - 1) * limit

    total_q = await db.execute(
        select(func.count()).select_from(Payment).where(Payment.user_id == current_user.id)
    )
    total = total_q.scalar() or 0

    result = await db.execute(
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    payments = result.scalars().all()

    return PaymentHistoryResponse(
        payments=[
            {
                "id": str(p.id),
                "amount": p.amount,
                "currency": p.currency,
                "status": p.status,
                "method": p.method,
                "transaction_id": p.transaction_id,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in payments
        ],
        pagination={
            "total": total,
            "page": page,
            "limit": limit,
            "pages": max(1, (total + limit - 1) // limit),
        },
    )
