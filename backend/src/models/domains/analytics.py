import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


class Analytics(Base):
    __tablename__ = "analytics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), unique=True, server_default=func.now()
    )
    total_pickups: Mapped[int]
    completed_pickups: Mapped[int]
    revenue: Mapped[float]
    avg_rating: Mapped[float]
    active_users: Mapped[int]
    active_collectors: Mapped[int]


class Earnings(Base):
    __tablename__ = "earnings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    amount: Mapped[float]
    currency: Mapped[str] = mapped_column(String(3), default="NGN")
    source: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="earnings")

    __table_args__ = (
        Index("idx_earnings_user_id", "user_id"),
        Index("idx_earnings_date", "date"),
    )


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    collector_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rating: Mapped[int]
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(
        "User", foreign_keys=[user_id], back_populates="user_feedback"
    )
    collector: Mapped["User | None"] = relationship(
        "User", foreign_keys=[collector_id], back_populates="collector_feedback"
    )

    __table_args__ = (
        Index("idx_feedback_user_id", "user_id"),
        Index("idx_feedback_collector_id", "collector_id"),
        Index("idx_feedback_created_at", "created_at"),
    )
