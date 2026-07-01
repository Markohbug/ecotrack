from datetime import datetime

from pydantic import BaseModel, Field


class InitializePaymentRequest(BaseModel):
    pickup_id: str
    amount: float = Field(..., gt=0)
    method: str = Field(..., pattern=r'^(CARD|BANK_TRANSFER|USSD|MOBILE_MONEY|WALLET)$')
    email: str


class PaymentInitResponse(BaseModel):
    message: str
    payment: dict


class VerifyPaymentRequest(BaseModel):
    reference: str


class WalletTopUpRequest(BaseModel):
    amount: float = Field(..., gt=0, ge=100)
    method: str = Field(..., pattern=r'^(CARD|BANK_TRANSFER|USSD|MOBILE_MONEY|WALLET)$')
    email: str


class WalletPayRequest(BaseModel):
    pickup_id: str


class WalletResponse(BaseModel):
    id: str
    user_id: str
    balance: float
    currency: str

    model_config = {"from_attributes": True}


class PaymentHistoryResponse(BaseModel):
    payments: list[dict]
    pagination: dict


class PaystackWebhookResponse(BaseModel):
    received: bool = True


class WalletPayResponse(BaseModel):
    message: str
    payment: dict
    new_balance: float
