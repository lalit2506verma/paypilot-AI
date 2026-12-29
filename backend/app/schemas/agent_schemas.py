from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


CustomerIntent = Literal[
    "PAYMENT_CLAIM",
    "PROMISE_TO_PAY",
    "PAYMENT_EXTENSION",
    "INVOICE_DISPUTE",
    "INVOICE_QUERY",
    "OTHER"
]


ProposedAction = Literal[
    "VERIFY_PAYMENT",
    "REVIEW_PAYMENT_PROMISE",
    "REVIEW_EXTENSION_REQUEST",
    "REVIEW_DISPUTE",
    "PROVIDE_INFORMATION",
    "REFRESH_DATA",
    "NO_ACTION",
    "MANUAL_REVIEW"
]


class ReplyAssessment(BaseModel):

    model_config = ConfigDict(extra="forbid")

    intents: list[CustomerIntent] = Field(min_length=1)

    summary: str

    customer_claim: str | None

    commitment_text: str | None

    proposed_actions: list[ProposedAction] = Field(
        min_length=1
    )

    draft_reply: str | None


class ReviewDecision(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    decision: Literal[
        "APPROVED",
        "REJECTED"
    ]

    reviewed_by: str = Field(
        min_length=1,
        max_length=100
    )

    reviewer_note: str = Field(
        min_length=1,
        max_length=2000
    )