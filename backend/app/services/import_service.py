from datetime import datetime, timezone, timedelta
from decimal import Decimal

from sqlalchemy import select, delete, text
from sqlalchemy.orm import Session

from backend.app.models import (
    Customer,
    Invoice,
    Payment,
    PaymentAllocation,
    ImportBatch
)

from backend.app.schemas.import_schemas import WorkbookData


class ImportConflictError(ValueError):
    pass


def to_paise(amount: Decimal) -> int:

    return int(amount * 100)


def validate_snapshot(
    db: Session,
    data: WorkbookData
):

    # Retrieve existing database records
    existing_customers = {
        customer.customer_id: customer
        for customer in db.scalars(
            select(Customer)
        ).all()
    }

    existing_invoices = {
        invoice.invoice_id: invoice
        for invoice in db.scalars(
            select(Invoice)
        ).all()
    }

    existing_payments = {
        payment.payment_id: payment
        for payment in db.scalars(
            select(Payment)
        ).all()
    }

    # Retrieve incoming workbook IDs
    incoming_customers = {
        customer.customer_id
        for customer in data.customers
    }

    incoming_invoices = {
        invoice.invoice_id
        for invoice in data.invoices
    }

    incoming_payments = {
        payment.payment_id
        for payment in data.payments
    }

    # Check for missing records
    missing_customers = (
        set(existing_customers) - incoming_customers
    )

    missing_invoices = (
        set(existing_invoices) - incoming_invoices
    )

    missing_payments = (
        set(existing_payments) - incoming_payments
    )

    if missing_customers:

        raise ImportConflictError(
            f"Snapshot is missing existing customers: "
            f"{sorted(missing_customers)}"
        )

    if missing_invoices:

        raise ImportConflictError(
            f"Snapshot is missing existing invoices: "
            f"{sorted(missing_invoices)}"
        )

    if missing_payments:

        raise ImportConflictError(
            f"Snapshot is missing existing payments: "
            f"{sorted(missing_payments)}"
        )

    # Prevent an existing invoice from being
    # reassigned to another customer
    for invoice in data.invoices:

        existing = existing_invoices.get(
            invoice.invoice_id
        )

        if existing is not None:

            if existing.customer_id != invoice.customer_id:

                raise ImportConflictError(
                    f"Invoice {invoice.invoice_id}: "
                    "Customer ID cannot be changed"
                )

    # Protect existing payment identity
    for payment in data.payments:

        existing = existing_payments.get(
            payment.payment_id
        )

        if existing is not None:

            if (
                existing.customer_id != payment.customer_id
                or existing.amount_paise != to_paise(
                    payment.amount
                )
                or existing.payment_date != payment.payment_date
            ):

                raise ImportConflictError(
                    f"Payment {payment.payment_id}: "
                    "Existing payment identity has changed. "
                    "Manual review is required."
                )


def import_workbook(
    db: Session,
    data: WorkbookData,
    filename: str,
    file_hash: str,
    validation_result: dict
):

    if not validation_result["valid"]:

        raise ValueError(
            "Workbook contains invalid records"
        )

    now = datetime.now(timezone.utc)

    source_as_of = (
        data.metadata.source_as_of.astimezone(
            timezone.utc
        )
    )

    # Reject unreasonable future export timestamps
    if source_as_of > now + timedelta(minutes=5):

        raise ImportConflictError(
            "Workbook export timestamp is in the future"
        )

    warnings = list(
        validation_result["warnings"]
    )

    # Historical data can be imported but must be flagged
    if now - source_as_of > timedelta(days=1):

        warnings.append(
            "Business data is more than 24 hours old. "
            "Refresh data before sending payment reminders."
        )

    # Start atomic transaction
    with db.begin():

        # Acquire SQLite write transaction before checks.
        # Prevent simultaneous imports from bypassing
        # duplicate and timestamp validation.
        db.execute(text("BEGIN IMMEDIATE"))

        # 1. Detect identical workbook
        duplicate = db.scalar(
            select(ImportBatch).where(
                ImportBatch.file_hash == file_hash
            )
        )

        if duplicate is not None:

            raise ImportConflictError(
                "This workbook has already been imported"
            )

        # 2. Find latest successful import
        latest_batch = db.scalar(
            select(ImportBatch)
            .order_by(ImportBatch.id.desc())
            .limit(1)
        )

        if latest_batch is not None:

            latest_source_date = datetime.fromisoformat(
                latest_batch.source_as_of
            )

            if source_as_of <= latest_source_date:

                raise ImportConflictError(
                    "Workbook must have a newer "
                    "source_as_of timestamp"
                )

        # 3. Validate complete snapshot
        validate_snapshot(db, data)

        # 4. Insert or update customers
        for customer in data.customers:

            db.merge(
                Customer(
                    **customer.model_dump()
                )
            )

        db.flush()

        # 5. Insert or update invoices
        for invoice in data.invoices:

            db.merge(
                Invoice(
                    **invoice.model_dump(
                        exclude={"amount"}
                    ),
                    amount_paise=to_paise(
                        invoice.amount
                    )
                )
            )

        db.flush()

        # 6. Insert or update payments
        for payment in data.payments:

            db.merge(
                Payment(
                    **payment.model_dump(
                        exclude={"amount"}
                    ),
                    amount_paise=to_paise(
                        payment.amount
                    )
                )
            )

        db.flush()

        # 7. Replace payment allocations using
        # the complete validated snapshot
        db.execute(
            delete(PaymentAllocation)
        )

        for allocation in data.allocations:

            db.add(
                PaymentAllocation(
                    payment_id=allocation.payment_id,
                    invoice_id=allocation.invoice_id,
                    allocated_amount_paise=to_paise(
                        allocation.allocated_amount
                    )
                )
            )

        db.flush()

        # 8. Create import history
        batch = ImportBatch(
            filename=filename,
            file_hash=file_hash,
            source_system=data.metadata.source_system,
            source_as_of=source_as_of.isoformat(),
            imported_at=now.isoformat(),
            schema_version=data.metadata.schema_version,
            summary=validation_result["summary"],
            warnings=warnings
        )

        db.add(batch)

        db.flush()

        import_id = batch.id

    return {

        "message": "Workbook imported successfully",

        "import_id": import_id,

        "source_as_of": source_as_of.isoformat(),

        "summary": validation_result["summary"],

        "warnings": warnings
    }