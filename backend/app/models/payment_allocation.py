from sqlalchemy import (
    ForeignKey,
    Integer,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"

    payment_id: Mapped[str] = mapped_column(
        ForeignKey("payments.payment_id"),
        primary_key=True
    )

    invoice_id: Mapped[str] = mapped_column(
        ForeignKey("invoices.invoice_id"),
        primary_key=True
    )

    allocated_amount_paise: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "allocated_amount_paise > 0",
            name="allocation_amount_positive"
        ),
    )