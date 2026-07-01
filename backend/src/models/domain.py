import uuid
from datetime import datetime
from decimal import Decimal

from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    address: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(20), default="USER")
    is_active: Mapped[bool] = mapped_column(default=True)
    email_verified: Mapped[bool] = mapped_column(default=False)
    referral_code: Mapped[str | None] = mapped_column(String(50), unique=True)
    password_reset_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_reset_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    wallet: Mapped["Wallet"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    user_pickups: Mapped[list["PickupRequest"]] = relationship(
        "PickupRequest", foreign_keys="PickupRequest.user_id",
        back_populates="user", cascade="all, delete-orphan"
    )
    collector_pickups: Mapped[list["PickupRequest"]] = relationship(
        "PickupRequest", foreign_keys="PickupRequest.collector_id",
        back_populates="collector"
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="user")
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    reward_points: Mapped[list["RewardPoint"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    referrals_made: Mapped[list["Referral"]] = relationship(
        "Referral", foreign_keys="Referral.referrer_id",
        back_populates="referrer", cascade="all, delete-orphan"
    )
    referral_used: Mapped["Referral | None"] = relationship(
        "Referral", foreign_keys="Referral.referred_id",
        back_populates="referred", uselist=False
    )
    redemptions: Mapped[list["RewardRedemption"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    conversations: Mapped[list["ChatConversation"]] = relationship(
        back_populates="user"
    )
    user_feedback: Mapped[list["Feedback"]] = relationship(
        "Feedback", foreign_keys="Feedback.user_id",
        back_populates="user", cascade="all, delete-orphan"
    )
    collector_feedback: Mapped[list["Feedback"]] = relationship(
        "Feedback", foreign_keys="Feedback.collector_id",
        back_populates="collector"
    )
    earnings: Mapped[list["Earnings"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    device_tokens: Mapped[list["DeviceToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_users_email", "email"),
        Index("idx_users_role", "role"),
        Index("idx_users_referral_code", "referral_code"),
    )


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=12, scale=2), default=Decimal("0.00")
    )
    currency: Mapped[str] = mapped_column(String(3), default="NGN")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="wallet")
    transactions: Mapped[list["WalletTransaction"]] = relationship(
        back_populates="wallet", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("idx_wallets_user_id", "user_id"),)


class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    wallet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("wallets.id", ondelete="CASCADE")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=12, scale=2))
    transaction_type: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)
    reference: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    wallet: Mapped["Wallet"] = relationship(back_populates="transactions")

    __table_args__ = (
        Index("idx_wallet_tx_wallet_id", "wallet_id"),
        Index("idx_wallet_tx_created_at", "created_at"),
    )


class WasteReport(Base):
    __tablename__ = "waste_reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    location: Mapped[WKBElement] = mapped_column(Geometry("POINT", srid=4326))
    address: Mapped[str | None] = mapped_column(Text)
    waste_type: Mapped[str] = mapped_column(String(50))
    weight_kg: Mapped[float | None]
    image_urls: Mapped[list | None] = mapped_column(JSONB, default=list)
    ai_validation_status: Mapped[str] = mapped_column(
        String(20), default="PENDING"
    )
    ai_confidence_score: Mapped[float | None]
    ai_analysis_result: Mapped[dict | None] = mapped_column(JSONB, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_waste_reports_user_id", "user_id"),
        Index("idx_waste_reports_ai_status", "ai_validation_status"),
        Index(
            "idx_waste_reports_location",
            "location",
            postgresql_using="gist",
        ),
    )


# ---------------------------------------------------------------------------
# Pessimistic-locking wallet updater
# ---------------------------------------------------------------------------
class BlacklistedToken(Base):
    __tablename__ = "blacklisted_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    token_hash: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


async def update_wallet_balance(
    db: "AsyncSession",
    wallet_id: uuid.UUID,
    amount: Decimal,
    tx_type: str,
    source: str,
    reference: str,
    description: str | None = None,
) -> Wallet:
    """
    Atomically update a wallet balance with a row-level pessimistic lock.

    Uses ``SELECT ... FOR UPDATE`` to lock the wallet row, preventing
    concurrent transactions from creating a race on the balance.

    Returns the refreshed Wallet with its new balance committed.
    """
    from sqlalchemy import select

    result = await db.execute(
        select(Wallet).where(Wallet.id == wallet_id).with_for_update()
    )
    wallet = result.scalar_one_or_none()
    if wallet is None:
        raise ValueError(f"Wallet {wallet_id} not found")

    new_balance: Decimal = wallet.balance + amount
    if new_balance < Decimal("0.00"):
        raise ValueError("Insufficient wallet balance")

    wallet.balance = new_balance
    db.add(wallet)

    tx = WalletTransaction(
        wallet_id=wallet_id,
        amount=amount,
        transaction_type=tx_type,
        source=source,
        reference=reference,
        description=description,
    )
    db.add(tx)

    await db.flush()
    await db.refresh(wallet)
    return wallet
