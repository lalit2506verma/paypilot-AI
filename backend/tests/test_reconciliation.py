from datetime import date

import pytest

from backend.app.models import (
    Customer,
    Invoice,
    Payment
)

from backend.app.services.reconciliation_service import (
    reconcile_invoice,
    calculate_payment_status
)


# Test different payment statuses
@pytest.mark.parametrize(
    "paid, expected",
    [
        (0, "UNPAID"),
        (2500000, "PARTIALLY_PAID"),
        (5000000, "SETTLED"),
        (6000000, "OVERPAID")
    ]
)
def test_payment_status(paid, expected):

    assert calculate_payment_status(
        5000000,
        paid
    ) == expected


# Create reusable test records
def get_test_data(
    payment_status="RECORDED",
    disputed=False,
    invoice_status="ACTIVE"
):

    customer = Customer(
        customer_id="C001",
        name="Test Customer",
        email="test@example.com"
    )

    invoice = Invoice(
        invoice_id="INV001",
        customer_id="C001",
        amount_paise=5000000,
        invoice_date=date(2026, 12, 1),
        due_date=date(2026, 12, 15),
        status=invoice_status,
        disputed=disputed
    )

    payment = Payment(
        payment_id="PAY001",
        customer_id="C001",
        amount_paise=2500000,
        payment_date=date(2026, 12, 12),
        payment_mode="BANK_TRANSFER",
        status=payment_status
    )

    return customer, invoice, payment


def run_reconciliation(
    payment_status="RECORDED",
    stale=False,
    disputed=False,
    invoice_status="ACTIVE",
    unallocated=0
):

    customer, invoice, payment = get_test_data(
        payment_status,
        disputed,
        invoice_status
    )

    return reconcile_invoice(
        invoice=invoice,
        customer=customer,
        allocated_payments=[
            (payment, 2500000)
        ],
        unallocated_amount_paise=unallocated,
        unallocated_pending_paise=0,
        data_stale=stale,
        today=date(2026, 12, 28)
    )


def test_partial_payment():

    result = run_reconciliation()

    assert result["outstanding_amount_paise"] == 2500000
    assert result["payment_status"] == "PARTIALLY_PAID"
    assert result["days_overdue"] == 13
    assert result["reminder_eligible"] is True


def test_pending_payment():

    result = run_reconciliation(
        payment_status="PENDING"
    )

    assert result["outstanding_amount_paise"] == 5000000
    assert result["reminder_eligible"] is False

    assert "PENDING_PAYMENT_VERIFICATION" in (
        result["blocking_reasons"]
    )


def test_reversed_payment():

    result = run_reconciliation(
        payment_status="REVERSED"
    )

    assert result["outstanding_amount_paise"] == 5000000
    assert result["reminder_eligible"] is False

    assert "REVERSED_PAYMENT_REVIEW" in (
        result["blocking_reasons"]
    )


def test_stale_data():

    result = run_reconciliation(
        stale=True
    )

    assert result["reminder_eligible"] is False

    assert "STALE_BUSINESS_DATA" in (
        result["blocking_reasons"]
    )


def test_disputed_invoice():

    result = run_reconciliation(
        disputed=True
    )

    assert result["reminder_eligible"] is False

    assert "INVOICE_DISPUTED" in (
        result["blocking_reasons"]
    )


def test_cancelled_invoice():

    result = run_reconciliation(
        invoice_status="CANCELLED"
    )

    assert result["reminder_eligible"] is False
    assert result["is_overdue"] is False


def test_unallocated_payment():

    result = run_reconciliation(
        unallocated=150000
    )

    assert result["reminder_eligible"] is False

    assert "CUSTOMER_HAS_UNALLOCATED_PAYMENT" in (
        result["blocking_reasons"]
    )