from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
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


# Convert rupees to integer paise
def to_paise(amount: Decimal) -> int:

    return int(amount * 100)


def import_workbook(
    db: Session,
    data: WorkbookData,
    filename: str,
    file_hash: str,
    validation_result: dict
):

    # Never import invalid records
    if not validation_result["valid"]:
        raise ValueError("Workbook contains invalid records")

    # Start a database transaction
    with db.begin():

        # MVP currently supports the first import only.
        models = [
            ImportBatch,
            Customer,
            Invoice,
            Payment,
            PaymentAllocation
        ]

        for model in models:

            existing = db.scalar(
                select(model).limit(1)
            )

            if existing is not None:
                raise ImportConflictError(
                    "Business data already exists. "
                    "Updated imports are not supported yet."
                )

        # Create import history record
        batch = ImportBatch(
            id=1,
            filename=filename,
            file_hash=file_hash,
            source_system=data.metadata.source_system,
            source_as_of=(
                data.metadata.source_as_of.isoformat()
            ),
            imported_at=(
                datetime.now(timezone.utc).isoformat()
            ),
            schema_version=data.metadata.schema_version,
            summary=validation_result["summary"],
            warnings=validation_result["warnings"]
        )

        db.add(batch)

        db.flush()

        # 1. Insert customers
        for customer in data.customers:

            db.add(
                Customer(
                    **customer.model_dump()
                )
            )

        db.flush()

        # 2. Insert invoices
        for invoice in data.invoices:

            db.add(
                Invoice(
                    **invoice.model_dump(
                        exclude={"amount"}
                    ),
                    amount_paise=to_paise(invoice.amount)
                )
            )

        db.flush()

        # 3. Insert payments
        for payment in data.payments:

            db.add(
                Payment(
                    **payment.model_dump(
                        exclude={"amount"}
                    ),
                    amount_paise=to_paise(payment.amount)
                )
            )

        db.flush()

        # 4. Insert payment allocations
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

    return {
        "message": "Workbook imported successfully",
        "import_id": 1,
        "source_as_of": (
            data.metadata.source_as_of.isoformat()
        ),
        "summary": validation_result["summary"],
        "warnings": validation_result["warnings"]
    }