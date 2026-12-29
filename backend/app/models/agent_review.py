from sqlalchemy import (
    String,
    Integer,
    Text,
    JSON,
    ForeignKey,
    CheckConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class AgentReview(Base):

    __tablename__ = "agent_reviews"

    review_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    invoice_id: Mapped[str] = mapped_column(
        ForeignKey("invoices.invoice_id"),
        nullable=False,
        index=True
    )

    customer_reply: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    analysis_result: Mapped[dict] = mapped_column(
        JSON,
        nullable=False
    )

    source_as_of: Mapped[str] = mapped_column(
        String(40),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="PENDING_REVIEW",
        nullable=False,
        index=True
    )

    created_at: Mapped[str] = mapped_column(
        String(40),
        nullable=False
    )

    reviewed_by: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    reviewed_at: Mapped[str | None] = mapped_column(
        String(40),
        nullable=True
    )

    reviewer_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    __table_args__ = (

        CheckConstraint(
            "status IN ("
            "'PENDING_REVIEW', "
            "'APPROVED', "
            "'REJECTED'"
            ")",
            name="valid_agent_review_status"
        ),

    )