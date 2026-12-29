import json

from backend.app.database import SessionLocal

from backend.app.schemas.agent_schemas import (
    ReviewDecision
)

from backend.app.services.review_service import (
    list_agent_reviews,
    get_agent_review,
    decide_agent_review
)


def main():

    with SessionLocal() as db:

        reviews = list_agent_reviews(
            db,
            status="PENDING_REVIEW"
        )

    if not reviews:

        print("No pending reviews available.")

        return

    print("\nPending Reviews")
    print("-" * 50)

    for review in reviews:

        print(
            f"Review ID: {review['review_id']} | "
            f"Invoice: {review['invoice_id']} | "
            f"Status: {review['status']}"
        )

    try:

        review_id = int(
            input("\nEnter review ID: ")
        )

        with SessionLocal() as db:

            review = get_agent_review(
                db,
                review_id
            )

        print("\nReview Details:")

        print(json.dumps(
            review,
            indent=4,
            default=str
        ))

        action = input(
            "\nEnter APPROVED or REJECTED: "
        ).strip().upper()

        reviewer = input(
            "Enter reviewer name: "
        )

        note = input(
            "Enter reviewer note: "
        )

        decision = ReviewDecision.model_validate({
            "decision": action,
            "reviewed_by": reviewer,
            "reviewer_note": note
        })

        with SessionLocal() as db:

            result = decide_agent_review(
                db=db,
                review_id=review_id,
                decision=decision
            )

        print("\nDecision recorded successfully.")

        print(json.dumps(
            result,
            indent=4,
            default=str
        ))

    except Exception as error:

        print(f"Review failed: {error}")


if __name__ == "__main__":

    main()