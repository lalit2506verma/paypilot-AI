from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy.orm import Session

from backend.app.database import get_db

from backend.app.services.reconciliation_service import (
    get_reconciliation_report
)


router = APIRouter(
    prefix="/api/reconciliation",
    tags=["Reconciliation"]
)


@router.get("/")
def get_report(
    db: Session = Depends(get_db)
):

    return get_reconciliation_report(db)


@router.get("/invoices/{invoice_id}")
def get_invoice_reconciliation(
    invoice_id: str,
    db: Session = Depends(get_db)
):

    report = get_reconciliation_report(db)

    for invoice in report["invoices"]:

        if invoice["invoice_id"] == invoice_id:

            return {
                "source_as_of": report["source_as_of"],
                "data_stale": report["data_stale"],
                "invoice": invoice
            }

    raise HTTPException(
        status_code=404,
        detail="Invoice not found"
    )