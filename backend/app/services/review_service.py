import json

from datetime import datetime, timezone

from sqlalchemy import select, text

from sqlalchemy.orm import Session

from backend.app.models import (
    AgentReview,
    ImportBatch
)

from backend.app.schemas.agent_schemas import (
    ReviewDecision
)

from backend.app.services.reconciliation_service import (
    get_reconciliation_report
)

class ReviewNotFoundError(ValueError):
    pass


class ReviewConflictError(ValueError):
    pass

def serialize_review(review: AgentReview) -> dict:

    return {
        "review_id": review.review_id,
        "invoice_id": review.invoice_id,
        "customer_reply": review.customer_reply,
        "analysis_result": review.analysis_result,
        "source_as_of": review.source_as_of,
        "status": review.status,
        "created_at": review.created_at,
        "reviewed_by": review.reviewed_by,
        "reviewed_at": review.reviewed_at,
        "reviewer_note": review.reviewer_note
    }


def create_agent_review(
    db: Session,
    customer_reply: str,
    result: dict
) -> dict:

    # Convert dates and timestamps into JSON-safe strings.
    analysis = json.loads(
        json.dumps(result, default=str)
    )

    source_as_of = analysis["invoice_facts"]["source_as_of"]

    if source_as_of is None:

        raise ValueError(
            "No imported business data is available."
        )

    source_date = datetime.fromisoformat(
        source_as_of
    )

    with db.begin():

        # Prevent concurrent Excel imports while saving.
        db.execute(text("BEGIN IMMEDIATE"))

        latest_batch = db.scalar(
            select(ImportBatch)
            .order_by(ImportBatch.id.desc())
            .limit(1)
        )

        if latest_batch is None:

            raise ValueError(
                "No business data has been imported."
            )

        latest_source_date = datetime.fromisoformat(
            latest_batch.source_as_of
        )

        if source_date != latest_source_date:

            raise ValueError(
                "Business data changed during analysis. "
                "Please rerun the agent."
            )

        review = AgentReview(

            invoice_id=analysis["invoice_id"],

            customer_reply=customer_reply,

            analysis_result=analysis,

            source_as_of=source_date.isoformat(),

            status="PENDING_REVIEW",

            created_at=datetime.now(
                timezone.utc
            ).isoformat()

        )

        db.add(review)

        db.flush()

        response = serialize_review(review)

    return response


def get_agent_review(
    db: Session,
    review_id: int
) -> dict:

    review = db.get(
        AgentReview,
        review_id
    )

    if review is None:

        raise ValueError(
            f"Review {review_id} not found"
        )

    return serialize_review(review)


def list_agent_reviews(
    db: Session,
    status: str | None = None
) -> list[dict]:

    statement = select(AgentReview)

    if status is not None:

        statement = statement.where(
            AgentReview.status == status
        )

    statement = statement.order_by(
        AgentReview.review_id.desc()
    )

    reviews = db.scalars(statement).all()

    return [
        serialize_review(review)
        for review in reviews
    ]

def validate_review_for_approval(
    db: Session,
    review: AgentReview,
    now: datetime
) -> None:

    # Recalculate the financial information using
    # the caller's existing transaction.
    report = get_reconciliation_report(
        db=db,
        now=now,
        manage_transaction=False
    )

    current_source = report["source_as_of"]

    saved_source = datetime.fromisoformat(
        review.source_as_of
    )

    # Rule 1: Check whether the Excel source changed.
    if current_source != saved_source:

        raise ReviewConflictError(
            "A newer business data snapshot is available. "
            "Please rerun the agent analysis."
        )

    # Rule 2: Find the latest invoice information.
    current_invoice = next(
        (
            invoice
            for invoice in report["invoices"]
            if invoice["invoice_id"] == review.invoice_id
        ),
        None
    )

    if current_invoice is None:

        raise ReviewConflictError(
            "The invoice is no longer available."
        )

    saved_facts = review.analysis_result["invoice_facts"]

    saved_invoice = dict(
        saved_facts["invoice"]
    )

    latest_invoice = dict(current_invoice)

    # Remove fields not required for comparison.
    latest_invoice.pop("customer_name", None)

    # Overdue days naturally increase over time.
    latest_invoice.pop("days_overdue", None)
    saved_invoice.pop("days_overdue", None)

    # Convert Python dates into JSON-compatible strings.
    latest_invoice = json.loads(
        json.dumps(latest_invoice, default=str)
    )

    # Rule 3: Compare recorded financial facts.
    if saved_invoice != latest_invoice:

        raise ReviewConflictError(
            "Invoice information has changed. "
            "Please rerun the agent analysis."
        )

    # Rule 4: Check whether data freshness changed.
    if report["data_stale"] != saved_facts["data_stale"]:

        raise ReviewConflictError(
            "Business data freshness has changed. "
            "Please rerun the agent analysis."
        )

    # Rule 5: Stale data can only be reviewed as
    # an investigation that includes a refresh.
    if report["data_stale"]:

        required_actions = review.analysis_result[
            "review_policy"
        ]["required_actions"]

        if "REFRESH_DATA" not in required_actions:

            raise ReviewConflictError(
                "The recommendation must include "
                "refreshing stale business data."
            )


def decide_agent_review(
    db: Session,
    review_id: int,
    decision: ReviewDecision,
    now: datetime | None = None
) -> dict:

    if now is None:

        now = datetime.now(timezone.utc)

    with db.begin():

        # Acquire the SQLite write transaction.
        db.execute(text("BEGIN IMMEDIATE"))

        review = db.get(
            AgentReview,
            review_id
        )

        if review is None:

            raise ReviewNotFoundError(
                f"Review {review_id} not found."
            )

        # Prevent repeated or conflicting decisions.
        if review.status != "PENDING_REVIEW":

            raise ReviewConflictError(
                f"Review {review_id} has already "
                f"been {review.status.lower()}."
            )

        # Approval requires revalidation.
        # Rejection does not.
        if decision.decision == "APPROVED":

            validate_review_for_approval(
                db=db,
                review=review,
                now=now
            )

        # Record the human's decision.
        review.status = decision.decision

        review.reviewed_by = decision.reviewed_by

        review.reviewer_note = decision.reviewer_note

        review.reviewed_at = now.isoformat()

        db.flush()

        response = serialize_review(review)

    return response