from datetime import (
    date,
    datetime,
    timedelta,
    timezone
)

import pytest

from sqlalchemy import create_engine, update
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base

from backend.app.models import (
    Customer,
    Invoice,
    ImportBatch
)

from backend.app.schemas.agent_schemas import (
    ReviewDecision
)

from backend.app.services.reconciliation_service import (
    get_reconciliation_report
)

from backend.app.services.review_service import (
    create_agent_review,
    decide_agent_review,
    get_agent_review,
    ReviewConflictError,
    ReviewNotFoundError
)


@pytest.fixture
def review_data():

    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(engine)

    TestSession = sessionmaker(bind=engine)

    # Fixed clock makes tests independent of
    # the actual day on which pytest runs.
    now = datetime(
        2026, 12, 29, 10, 0,
        tzinfo=timezone.utc
    )

    source_date = now - timedelta(hours=1)

    with TestSession.begin() as db:

        db.add(Customer(
            customer_id="C001",
            name="Test Customer",
            email="test@example.com"
        ))

        db.flush()

        db.add(Invoice(
            invoice_id="INV001",
            customer_id="C001",
            amount_paise=700000,
            invoice_date=date(2026, 12, 1),
            due_date=date(2026, 12, 20),
            status="ACTIVE",
            disputed=False
        ))

        db.add(ImportBatch(
            filename="sample.xlsx",
            file_hash="test-hash-1",
            source_system="EXCEL",
            source_as_of=source_date.isoformat(),
            imported_at=now.isoformat(),
            schema_version=1,
            summary={},
            warnings=[]
        ))

    with TestSession() as db:

        report = get_reconciliation_report(
            db,
            now=now
        )

        invoice = dict(report["invoices"][0])
        invoice.pop("customer_name", None)

        result = {
            "invoice_id": "INV001",
            "invoice_facts": {
                "source_as_of": report["source_as_of"],
                "data_stale": report["data_stale"],
                "invoice": invoice
            },
            "review_policy": {
                "required_actions": [
                    "VERIFY_PAYMENT",
                    "MANUAL_REVIEW"
                ]
            }
        }

    with TestSession() as db:

        saved = create_agent_review(
            db,
            customer_reply="I have already paid.",
            result=result
        )

    yield TestSession, saved["review_id"], now

    engine.dispose()


def make_decision(action: str):

    return ReviewDecision.model_validate({
        "decision": action,
        "reviewed_by": "Test Reviewer",
        "reviewer_note": "Test decision"
    })


def test_approve_review(review_data):

    Session, review_id, now = review_data

    with Session() as db:

        result = decide_agent_review(
            db,
            review_id,
            make_decision("APPROVED"),
            now=now
        )

    assert result["status"] == "APPROVED"
    assert result["reviewed_by"] == "Test Reviewer"
    assert result["reviewed_at"] is not None

    with Session() as db:

        saved = get_agent_review(db, review_id)

        assert saved["status"] == "APPROVED"


def test_reject_review(review_data):

    Session, review_id, now = review_data

    with Session() as db:

        result = decide_agent_review(
            db,
            review_id,
            make_decision("REJECTED"),
            now=now
        )

    assert result["status"] == "REJECTED"


def test_duplicate_decision(review_data):

    Session, review_id, now = review_data

    with Session() as db:

        decide_agent_review(
            db,
            review_id,
            make_decision("APPROVED"),
            now=now
        )

    with Session() as db:

        with pytest.raises(ReviewConflictError):

            decide_agent_review(
                db,
                review_id,
                make_decision("REJECTED"),
                now=now
            )


def test_review_not_found(review_data):

    Session, _, now = review_data

    with Session() as db:

        with pytest.raises(ReviewNotFoundError):

            decide_agent_review(
                db,
                99999,
                make_decision("APPROVED"),
                now=now
            )


def test_changed_snapshot_blocks_approval(review_data):

    Session, review_id, now = review_data

    with Session.begin() as db:

        db.add(ImportBatch(
            filename="updated.xlsx",
            file_hash="test-hash-2",
            source_system="EXCEL",
            source_as_of=now.isoformat(),
            imported_at=now.isoformat(),
            schema_version=1,
            summary={},
            warnings=[]
        ))

    with Session() as db:

        with pytest.raises(ReviewConflictError):

            decide_agent_review(
                db,
                review_id,
                make_decision("APPROVED"),
                now=now
            )

    # Rejection must still be possible.
    with Session() as db:

        result = decide_agent_review(
            db,
            review_id,
            make_decision("REJECTED"),
            now=now
        )

    assert result["status"] == "REJECTED"


def test_changed_invoice_blocks_approval(review_data):

    Session, review_id, now = review_data

    with Session.begin() as db:

        db.execute(
            update(Invoice)
            .where(Invoice.invoice_id == "INV001")
            .values(amount_paise=400000)
        )

    with Session() as db:

        with pytest.raises(ReviewConflictError):

            decide_agent_review(
                db,
                review_id,
                make_decision("APPROVED"),
                now=now
            )


def test_data_becomes_stale(review_data):

    Session, review_id, now = review_data

    with Session() as db:

        with pytest.raises(ReviewConflictError):

            decide_agent_review(
                db,
                review_id,
                make_decision("APPROVED"),
                now=now + timedelta(days=2)
            )


def test_blank_reviewer_is_rejected():

    from pydantic import ValidationError

    with pytest.raises(ValidationError):

        ReviewDecision.model_validate({
            "decision": "APPROVED",
            "reviewed_by": "   ",
            "reviewer_note": "Test decision"
        })