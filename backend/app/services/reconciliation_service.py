from contextlib import nullcontext
from collections import defaultdict
from datetime import datetime, date, timezone, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.app.models import (
    Customer,
    Invoice,
    Payment,
    PaymentAllocation,
    ImportBatch
)

def calculate_payment_status(
    invoice_amount: int,
    paid_amount: int
) -> str:

    if paid_amount > invoice_amount:
        return "OVERPAID"

    if paid_amount == invoice_amount:
        return "SETTLED"

    if paid_amount > 0:
        return "PARTIALLY_PAID"

    return "UNPAID"


def reconcile_invoice(
    invoice: Invoice,
    customer: Customer,
    allocated_payments: list[tuple[Payment, int]],
    unallocated_amount_paise: int,
    unallocated_pending_paise: int,
    data_stale: bool,
    today: date
):

    paid_amount = 0
    pending_amount = 0
    reversed_amount = 0
    recorded_dates = []

    # Process each allocated payment
    for payment, allocated_amount in allocated_payments:

        if payment.status == "RECORDED":

            paid_amount += allocated_amount

            recorded_dates.append(
                payment.payment_date
            )

        elif payment.status == "PENDING":

            pending_amount += allocated_amount

        elif payment.status == "REVERSED":

            reversed_amount += allocated_amount

    # Calculate outstanding and excess amounts
    balance = invoice.amount_paise - paid_amount

    outstanding_amount = max(0, balance)

    excess_amount = max(0, -balance)

    payment_status = calculate_payment_status(
        invoice.amount_paise,
        paid_amount
    )

    # Calculate overdue days
    is_overdue = (
        invoice.status == "ACTIVE"
        and outstanding_amount > 0
        and today > invoice.due_date
    )

    days_overdue = (
        (today - invoice.due_date).days
        if is_overdue
        else 0
    )

    # Check reminder eligibility
    blocking_reasons = []

    if invoice.status != "ACTIVE":

        blocking_reasons.append(
            f"INVOICE_{invoice.status}"
        )

    if outstanding_amount == 0:

        blocking_reasons.append(
            "NO_OUTSTANDING_BALANCE"
        )

    if not is_overdue:

        blocking_reasons.append(
            "INVOICE_NOT_OVERDUE"
        )

    if invoice.disputed:

        blocking_reasons.append(
            "INVOICE_DISPUTED"
        )

    if excess_amount > 0:

        blocking_reasons.append(
            "EXCESS_PAYMENT"
        )

    if pending_amount > 0:

        blocking_reasons.append(
            "PENDING_PAYMENT_VERIFICATION"
        )

    if reversed_amount > 0:

        blocking_reasons.append(
            "REVERSED_PAYMENT_REVIEW"
        )

    if unallocated_amount_paise > 0:

        blocking_reasons.append(
            "CUSTOMER_HAS_UNALLOCATED_PAYMENT"
        )

    if unallocated_pending_paise > 0:

        blocking_reasons.append(
            "CUSTOMER_HAS_UNALLOCATED_PENDING_PAYMENT"
        )

    if not customer.email:

        blocking_reasons.append(
            "CUSTOMER_EMAIL_MISSING"
        )

    if data_stale:

        blocking_reasons.append(
            "STALE_BUSINESS_DATA"
        )

    return {

        "invoice_id": invoice.invoice_id,

        "customer_id": customer.customer_id,

        "customer_name": customer.name,

        "invoice_date": invoice.invoice_date,

        "due_date": invoice.due_date,

        "invoice_amount_paise": invoice.amount_paise,

        "paid_amount_paise": paid_amount,

        "outstanding_amount_paise": outstanding_amount,

        "excess_amount_paise": excess_amount,

        "pending_amount_paise": pending_amount,

        "reversed_amount_paise": reversed_amount,

        "customer_unallocated_paise": (
            unallocated_amount_paise
        ),

        "last_payment_date": (
            max(recorded_dates)
            if recorded_dates
            else None
        ),

        "lifecycle_status": invoice.status,

        "payment_status": payment_status,

        "disputed": invoice.disputed,

        "is_overdue": is_overdue,

        "days_overdue": days_overdue,

        "reminder_eligible": len(blocking_reasons) == 0,

        "blocking_reasons": blocking_reasons
    }

def get_reconciliation_report(
    db: Session,
    now: datetime | None = None,
    *,
    manage_transaction: bool = True
):

    if now is None:
        now = datetime.now(timezone.utc)

    # Use the business timezone for due dates
    today = now.astimezone(
        ZoneInfo("Asia/Kolkata")
    ).date()

    # Reuse an existing transaction when required.
    if not manage_transaction and not db.in_transaction():

        raise RuntimeError(
            "An active database transaction is required"
        )
    
    with (
        db.begin()
        if manage_transaction
        else nullcontext()
    ):

        if manage_transaction:

            db.execute(text("BEGIN"))

        customers = {
            customer.customer_id: customer
            for customer in db.scalars(
                select(Customer)
            ).all()
        }

        invoices = db.scalars(
            select(Invoice)
            .order_by(Invoice.invoice_id)
        ).all()

        payments = {
            payment.payment_id: payment
            for payment in db.scalars(
                select(Payment)
            ).all()
        }

        allocations = db.scalars(
            select(PaymentAllocation)
        ).all()

        latest_batch = db.scalar(
            select(ImportBatch)
            .order_by(ImportBatch.id.desc())
            .limit(1)
        )

        # Check data freshness
        source_as_of = None
        data_stale = True

        if latest_batch is not None:

            source_as_of = datetime.fromisoformat(
                latest_batch.source_as_of
            )

            data_stale = (
                now - source_as_of
                > timedelta(hours=24)
            )

        # Group allocations by invoice
        invoice_allocations = defaultdict(list)

        # Track total allocations per payment
        payment_totals = defaultdict(int)

        for allocation in allocations:

            payment = payments[
                allocation.payment_id
            ]

            invoice_allocations[
                allocation.invoice_id
            ].append(
                (
                    payment,
                    allocation.allocated_amount_paise
                )
            )

            payment_totals[
                allocation.payment_id
            ] += allocation.allocated_amount_paise

        # Detect unallocated amounts by customer
        customer_unallocated = defaultdict(int)

        customer_pending = defaultdict(int)

        for payment in payments.values():

            unallocated = max(
                0,
                payment.amount_paise
                - payment_totals[payment.payment_id]
            )

            if payment.status == "RECORDED":

                customer_unallocated[
                    payment.customer_id
                ] += unallocated

            elif payment.status == "PENDING":

                customer_pending[
                    payment.customer_id
                ] += unallocated

        # Reconcile every invoice
        results = []

        for invoice in invoices:

            customer = customers[
                invoice.customer_id
            ]

            result = reconcile_invoice(
                invoice=invoice,
                customer=customer,
                allocated_payments=invoice_allocations[
                    invoice.invoice_id
                ],
                unallocated_amount_paise=customer_unallocated[
                    invoice.customer_id
                ],
                unallocated_pending_paise=customer_pending[
                    invoice.customer_id
                ],
                data_stale=data_stale,
                today=today
            )

            results.append(result)

        # Only active invoices contribute to
        # outstanding and overdue dashboard totals
        active_invoices = [
            item for item in results
            if item["lifecycle_status"] == "ACTIVE"
        ]

        summary = {

            "total_invoices": len(results),

            "active_invoice_amount_paise": sum(
                item["invoice_amount_paise"]
                for item in active_invoices
            ),

            "allocated_payment_paise": sum(
                item["paid_amount_paise"]
                for item in active_invoices
            ),

            "outstanding_amount_paise": sum(
                item["outstanding_amount_paise"]
                for item in active_invoices
            ),

            "overdue_amount_paise": sum(
                item["outstanding_amount_paise"]
                for item in active_invoices
                if item["is_overdue"]
            ),

            "unallocated_payment_paise": sum(
                customer_unallocated.values()
            ),

            "overdue_invoices": sum(
                1 for item in active_invoices
                if item["is_overdue"]
            ),

            "eligible_for_reminder": sum(
                1 for item in active_invoices
                if item["reminder_eligible"]
            )
        }

        return {
            "report_date": today,
            "source_as_of": source_as_of,
            "data_stale": data_stale,
            "summary": summary,
            "invoices": results
        }