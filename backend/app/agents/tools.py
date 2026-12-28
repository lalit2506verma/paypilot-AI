from sqlalchemy import select

from backend.app.database import SessionLocal

from backend.app.models import (
    Payment,
    PaymentAllocation
)

from backend.app.services.reconciliation_service import (
    get_reconciliation_report
)


def get_invoice_details(invoice_id: str) -> dict:

    with SessionLocal() as db:

        report = get_reconciliation_report(db)

        for invoice in report["invoices"]:

            if invoice["invoice_id"] == invoice_id:

                details = dict(invoice)

                # Avoid sending unnecessary personal data
                details.pop("customer_name", None)

                return {
                    "source_as_of": report["source_as_of"],
                    "data_stale": report["data_stale"],
                    "invoice": details
                }

        raise ValueError(
            f"Invoice {invoice_id} not found"
        )


def get_payment_history(invoice_id: str) -> list[dict]:

    with SessionLocal() as db:

        statement = (
            select(Payment, PaymentAllocation)
            .join(
                PaymentAllocation,
                Payment.payment_id ==
                PaymentAllocation.payment_id
            )
            .where(
                PaymentAllocation.invoice_id == invoice_id
            )
            .order_by(Payment.payment_date)
        )

        records = db.execute(statement).all()

        return [
            {
                "payment_id": payment.payment_id,
                "payment_date": payment.payment_date,
                "allocated_amount_paise": (
                    allocation.allocated_amount_paise
                ),
                "payment_status": payment.status,
                "payment_mode": payment.payment_mode
            }
            for payment, allocation in records
        ]