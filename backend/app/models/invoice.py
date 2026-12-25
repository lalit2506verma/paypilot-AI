from datetime import date

from sqlalchemy import (
    String,
    Integer,
    Date,
    Boolean,
    ForeignKey,
    CheckConstraint
)

from sqlalchemy.orm import Mapped, mapped_column
from backend.app.database import Base

class Invoice(Base):
    __tablename__ = "invoices"

    invoice_id: Mapped[str] = mapped_column(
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

    invoice_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    due_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE"
    )

    disputed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    __table_args__ = (
        CheckConstraint(
            "amount_paise > 0",
            name="invoice_amount_positive"
        ),
        CheckConstraint(
            "due_date >= invoice_date",
            name="valid_invoice_dates"
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'DRAFT', 'CANCELLED')",
            name="valid_invoice_status"
        ),
    )