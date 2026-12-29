from backend.app.schemas.agent_schemas import (
    CustomerIntent,
    ReplyAssessment
)

from backend.app.services.policy_service import (
    evaluate_review_policy
)


def make_invoice_facts():

    return {
        "data_stale": False,
        "invoice": {
            "disputed": False,
            "outstanding_amount_paise": 700000,
            "pending_amount_paise": 0,
            "reversed_amount_paise": 0,
            "customer_unallocated_paise": 0,
            "blocking_reasons": []
        }
    }


def make_assessment(intent: CustomerIntent = "OTHER"):

    intents: list[CustomerIntent] = [intent]

    return ReplyAssessment(
        intents=intents,
        summary="Test customer response",
        customer_claim=None,
        commitment_text=None,
        proposed_actions=["NO_ACTION"],
        draft_reply=None
    )


def test_stale_data_requires_refresh():

    facts = make_invoice_facts()

    facts["data_stale"] = True

    policy = evaluate_review_policy(
        facts,
        make_assessment()
    )

    assert "REFRESH_DATA" in policy["required_actions"]

    assert policy["automatic_reminder_allowed"] is False


def test_payment_claim_requires_verification():

    policy = evaluate_review_policy(
        make_invoice_facts(),
        make_assessment("PAYMENT_CLAIM")
    )

    assert "VERIFY_PAYMENT" in policy["required_actions"]

    assert policy["automatic_reply_allowed"] is False


def test_dispute_requires_review():

    policy = evaluate_review_policy(
        make_invoice_facts(),
        make_assessment("INVOICE_DISPUTE")
    )

    assert "REVIEW_DISPUTE" in policy["required_actions"]


def test_pending_payment_requires_verification():

    facts = make_invoice_facts()

    facts["invoice"]["pending_amount_paise"] = 300000

    policy = evaluate_review_policy(
        facts,
        make_assessment()
    )

    assert "VERIFY_PAYMENT" in policy["required_actions"]


def test_settled_invoice_blocks_reminder():

    facts = make_invoice_facts()

    facts["invoice"]["outstanding_amount_paise"] = 0

    policy = evaluate_review_policy(
        facts,
        make_assessment()
    )

    assert (
        "NO_OUTSTANDING_BALANCE"
        in policy["blocking_reasons"]
    )


def test_human_review_is_always_required():

    policy = evaluate_review_policy(
        make_invoice_facts(),
        make_assessment()
    )

    assert policy["requires_human_review"] is True

    assert policy["financial_changes_allowed"] is False

    assert policy["review_status"] == "PENDING_REVIEW"