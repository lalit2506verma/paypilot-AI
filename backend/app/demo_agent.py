import asyncio
import json

from dotenv import load_dotenv

from backend.app.database import (
    BASE_DIR,
    SessionLocal
)

from backend.app.core.observability import (
    configure_tracing
)

from backend.app.agents.collection_agent import (
    review_customer_reply
)

from backend.app.services.review_service import (
    create_agent_review
)


async def main():

    load_dotenv(BASE_DIR / ".env")

    invoice_id = input(
        "Enter invoice ID: "
    ).strip()

    customer_reply = input(
        "Enter customer response: "
    ).strip()

    if not invoice_id or not customer_reply:

        print("Invoice ID and response are required.")

        return

    trace_provider = None

    try:

        # Initialize Future AGI before executing the agent.
        trace_provider = configure_tracing()

        result = await review_customer_reply(
            invoice_id=invoice_id,
            customer_reply=customer_reply
        )

        # Save the recommendation in SQLite.
        with SessionLocal() as db:

            saved_review = create_agent_review(
                db=db,
                customer_reply=customer_reply,
                result=result
            )

        print(json.dumps(
            saved_review,
            indent=4,
            default=str
        ))

    except Exception as error:

        print(f"Agent execution failed: {error}")

    finally:

        if trace_provider is not None:

            # Finish exporting remaining traces.
            trace_provider.shutdown()


if __name__ == "__main__":

    asyncio.run(main())