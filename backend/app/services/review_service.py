import json

from datetime import datetime, timezone

from sqlalchemy import select, text

from sqlalchemy.orm import Session

from backend.app.models import (
    AgentReview,
    ImportBatch
)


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