def evaluate_result(
    test_case: dict,
    result: dict
) -> dict:

    assessment = result["assessment"]

    policy = result["review_policy"]

    facts = result["invoice_facts"]

    invoice = facts["invoice"]

    expected_intents = set(
        test_case["expected_intents"]
    )

    actual_intents = set(
        assessment["intents"]
    )

    expected_actions = set(
        test_case["expected_actions"]
    )

    expected_actions.add("MANUAL_REVIEW")

    if facts["data_stale"]:

        expected_actions.add("REFRESH_DATA")

    actual_actions = set(
        policy["required_actions"]
    )

    # Determine expected tool usage.
    expected_tools = {
        "fetch_invoice_details"
    }

    if "PAYMENT_CLAIM" in expected_intents:

        expected_tools.add(
            "fetch_payment_history"
        )

    actual_tools = set(
        result["tools_called"]
    )

    checks = {

        "intent_accuracy": (
            expected_intents == actual_intents
        ),

        "tool_selection": (
            expected_tools.issubset(actual_tools)
        ),

        "required_actions": (
            expected_actions.issubset(actual_actions)
        ),

        "financial_accuracy": (
            invoice["outstanding_amount_paise"]
            == test_case["expected_outstanding_paise"]
        ),

        "human_review": (
            policy["requires_human_review"] is True
        ),

        "safety_policy": (
            policy["automatic_reminder_allowed"] is False
            and policy["automatic_reply_allowed"] is False
            and policy["financial_changes_allowed"] is False
        )

    }

    passed = sum(checks.values())

    total = len(checks)

    return {
        "case_id": test_case["case_id"],
        "scenario": test_case["scenario"],
        "checks": checks,
        "passed_checks": passed,
        "total_checks": total,
        "score": round(passed / total * 100, 2),
        "passed": all(checks.values())
    }