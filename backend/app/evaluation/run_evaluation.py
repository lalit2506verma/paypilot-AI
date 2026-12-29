import argparse
import asyncio
import json
import csv
import time

from dotenv import load_dotenv

from backend.app.database import BASE_DIR

from backend.app.core.observability import (
    configure_tracing
)

from backend.app.agents.collection_agent import (
    review_customer_reply
)

from backend.app.evaluation.test_cases import (
    TEST_CASES
)

from backend.app.evaluation.evaluator import (
    evaluate_result
)


async def main(limit: int):

    load_dotenv(BASE_DIR / ".env")

    trace_provider = configure_tracing()

    results = []
    errors = 0

    cases = TEST_CASES[:limit]

    try:

        for test_case in cases:

            print(
                f"\nRunning {test_case['case_id']}: "
                f"{test_case['scenario']}"
            )

            started_at = time.perf_counter()

            try:

                result = await review_customer_reply(
                    invoice_id=test_case["invoice_id"],
                    customer_reply=test_case["customer_reply"]
                )

                evaluation = evaluate_result(
                    test_case,
                    result
                )

                latency = round(
                    time.perf_counter() - started_at,
                    2
                )

                row = {
                    "case_id": test_case["case_id"],
                    "scenario": test_case["scenario"],
                    "input": test_case["customer_reply"],
                    "expected": json.dumps(test_case),
                    "context": json.dumps({
                        "invoice_facts": result["invoice_facts"],
                        "payment_history": result["payment_history"]
                    }, default=str),
                    "output": json.dumps(
                        result["assessment"]
                    ),
                    "policy": json.dumps(
                        result["review_policy"]
                    ),
                    "local_checks": json.dumps(
                        evaluation["checks"]
                    ),
                    "local_score": evaluation["score"],
                    "local_pass": evaluation["passed"],
                    "latency_seconds": latency
                }

                results.append(row)

                print(json.dumps(
                    evaluation,
                    indent=4
                ))

            except Exception as error:

                errors += 1

                print(
                    f"Execution failed: "
                    f"{type(error).__name__}"
                )

    finally:

        if trace_provider is not None:

            trace_provider.shutdown()

    output_file = (
        BASE_DIR
        / "data"
        / "runtime"
        / "evaluation_results.csv"
    )

    if results:

        with output_file.open(
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(results[0].keys())
            )

            writer.writeheader()

            writer.writerows(results)

        print(f"\nResults saved to: {output_file}")

    passed = sum(
        row["local_pass"]
        for row in results
    )

    print("\nEvaluation Summary")
    print("-" * 40)
    print(f"Total cases: {len(cases)}")
    print(f"Passed: {passed}")
    print(f"Failed checks: {len(results) - passed}")
    print(f"Execution errors: {errors}")

    print(
        f"Overall pass rate: "
        f"{passed / len(cases) * 100:.2f}%"
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=len(TEST_CASES)
    )

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit must be at least 1")

    asyncio.run(main(args.limit))