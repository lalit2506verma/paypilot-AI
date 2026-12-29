import asyncio
import json

from dotenv import load_dotenv

from agents import set_trace_processors

from backend.app.database import BASE_DIR

from backend.app.agents.collection_agent import (
    review_customer_reply
)


async def main():

    load_dotenv(BASE_DIR / ".env")

    # Disable the default OpenAI trace exporter.
    # We will configure Future AGI tracing later.
    set_trace_processors([])

    invoice_id = input("Enter invoice ID: ").strip()

    customer_reply = input(
        "Enter customer response: "
    ).strip()

    if not invoice_id or not customer_reply:
        print("Invoice ID and response are required.")
        return

    try:

        result = await review_customer_reply(
            invoice_id=invoice_id,
            customer_reply=customer_reply
        )

        print(json.dumps(
            result,
            indent=4,
            default=str
        ))

    except Exception as error:

        print(f"Agent execution failed: {error}")


if __name__ == "__main__":

    asyncio.run(main())