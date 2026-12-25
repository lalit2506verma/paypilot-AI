from datetime import date

from sqlalchemy import (
    String,
    Integer,
    Date,
    ForeignKey,
    CheckConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base

class Payment(Base):
    __tablename__ = "payments"

    payment_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True
    )

    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.customer_id"),
        nullable=False,
        index=True
    )

    amount_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    payment_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    reference_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    payment_mode: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="RECORDED"
    )

    __table_args__ = (
        CheckConstraint(
            "amount_paise > 0",
            name="payment_amount_positive"
        ),
        CheckConstraint(
            "status IN ('RECORDED', 'PENDING', 'REVERSED')",
            name="valid_payment_status"
        ),
    )