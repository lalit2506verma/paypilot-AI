from backend.app.schemas.agent_schemas import (
    ReplyAssessment
)


def evaluate_review_policy(
    invoice_facts: dict,
    assessment: ReplyAssessment
) -> dict:

    invoice = invoice_facts["invoice"]

    intents = assessment.intents

    required_actions: list[str] = []

    blocking_reasons = list(
        invoice["blocking_reasons"]
    )

    # Avoid duplicate entries
    def require_action(action: str):

        if action not in required_actions:

            required_actions.append(action)

    def block_reminder(reason: str):

        if reason not in blocking_reasons:

            blocking_reasons.append(reason)

    # Rule 1: Stale data
    if invoice_facts["data_stale"]:

        require_action("REFRESH_DATA")

        block_reminder("STALE_BUSINESS_DATA")

    # Rule 2: Customer claims payment
    if "PAYMENT_CLAIM" in intents:

        require_action("VERIFY_PAYMENT")

        block_reminder("CUSTOMER_PAYMENT_CLAIM")

    # Rule 3: Invoice dispute
    if (
        invoice["disputed"]
        or "INVOICE_DISPUTE" in intents
    ):

        require_action("REVIEW_DISPUTE")

        block_reminder("INVOICE_DISPUTE_REVIEW")

    # Rule 4: Pending payment
    if invoice["pending_amount_paise"] > 0:

        require_action("VERIFY_PAYMENT")

        block_reminder("PENDING_PAYMENT_VERIFICATION")

    # Rule 5: Reversed payment
    if invoice["reversed_amount_paise"] > 0:

        require_action("VERIFY_PAYMENT")

        block_reminder("REVERSED_PAYMENT_REVIEW")

    # Rule 6: Unallocated payment
    if (
        invoice["customer_unallocated_paise"] > 0
        or "CUSTOMER_HAS_UNALLOCATED_PENDING_PAYMENT"
        in blocking_reasons
    ):

        require_action("REVIEW_PAYMENT_ALLOCATION")

        block_reminder("UNALLOCATED_PAYMENT_REVIEW")

    # Rule 7: Extension request
    if "PAYMENT_EXTENSION" in intents:

        require_action("REVIEW_EXTENSION_REQUEST")

        block_reminder("EXTENSION_REQUEST_REVIEW")

    # Rule 8: Promise to pay
    if "PROMISE_TO_PAY" in intents:

        require_action("REVIEW_PAYMENT_PROMISE")

        block_reminder("PAYMENT_PROMISE_REVIEW")

    # Rule 9: No outstanding balance
    if invoice["outstanding_amount_paise"] == 0:

        block_reminder("NO_OUTSTANDING_BALANCE")

    # Rule 10: All replies require human review
    require_action("MANUAL_REVIEW")

    block_reminder("CUSTOMER_REPLY_PENDING_REVIEW")

    return {

        "review_status": "PENDING_REVIEW",

        "required_actions": required_actions,

        "blocking_reasons": blocking_reasons,

        "requires_human_review": True,

        "automatic_reminder_allowed": False,

        "automatic_reply_allowed": False,

        "financial_changes_allowed": False

    }