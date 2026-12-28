from collections import defaultdict
from decimal import Decimal

from backend.app.schemas.import_schemas import (
    WorkbookData
)


def find_duplicates(values):

    seen = set()
    duplicates = set()

    for value in values:

        if value in seen:
            duplicates.add(value)

        seen.add(value)

    return duplicates


def validate_business_data(data: WorkbookData):

    errors = []
    warnings = []

    # 1. Check duplicate customer IDs
    for customer_id in find_duplicates(
        customer.customer_id
        for customer in data.customers
    ):
        errors.append(
            f"Duplicate customer ID: {customer_id}"
        )

    # 2. Check duplicate invoice IDs
    for invoice_id in find_duplicates(
        invoice.invoice_id
        for invoice in data.invoices
    ):
        errors.append(
            f"Duplicate invoice ID: {invoice_id}"
        )

    # 3. Check duplicate payment IDs
    for payment_id in find_duplicates(
        payment.payment_id
        for payment in data.payments
    ):
        errors.append(
            f"Duplicate payment ID: {payment_id}"
        )

    # Check repeated payment references
    payment_references = [
        (
            payment.customer_id,
            payment.payment_mode.casefold(),
            payment.reference_number.strip().casefold()
        )
        for payment in data.payments
        if payment.reference_number
    ]

    for customer_id, payment_mode, reference in find_duplicates(
        payment_references
    ):
        errors.append(
            f"Duplicate payment reference: {reference} "
            f"for customer {customer_id}"
        )

    # Create lookup dictionaries
    customers = {
        customer.customer_id: customer
        for customer in data.customers
    }

    invoices = {
        invoice.invoice_id: invoice
        for invoice in data.invoices
    }

    payments = {
        payment.payment_id: payment
        for payment in data.payments
    }

    # 4. Validate invoice-customer relationships
    for invoice in data.invoices:

        if invoice.customer_id not in customers:

            errors.append(
                f"Invoice {invoice.invoice_id}: "
                "Customer does not exist"
            )

        if invoice.invoice_date > data.metadata.source_as_of.date():

            errors.append(
                f"Invoice {invoice.invoice_id}: "
                "Invoice date is after the export date"
            )

    # 5. Validate payment-customer relationships
    for payment in data.payments:

        if payment.customer_id not in customers:

            errors.append(
                f"Payment {payment.payment_id}: "
                "Customer does not exist"
            )

        if payment.payment_date > data.metadata.source_as_of.date():

            errors.append(
                f"Payment {payment.payment_id}: "
                "Payment date is after the export date"
            )

    # 6. Check duplicate allocation combinations
    for payment_id, invoice_id in find_duplicates(
        (allocation.payment_id, allocation.invoice_id)
        for allocation in data.allocations
    ):
        errors.append(
            f"Duplicate allocation: "
            f"{payment_id} -> {invoice_id}"
        )

    # 7. Validate allocations
    payment_totals = defaultdict(Decimal)
    invoice_totals = defaultdict(Decimal)

    for allocation in data.allocations:

        payment = payments.get(allocation.payment_id)
        invoice = invoices.get(allocation.invoice_id)

        if payment is None:

            errors.append(
                f"Unknown payment: {allocation.payment_id}"
            )

        if invoice is None:

            errors.append(
                f"Unknown invoice: {allocation.invoice_id}"
            )

        if payment is None or invoice is None:
            continue

        # Check that payment and invoice belong
        # to the same customer
        if payment.customer_id != invoice.customer_id:

            errors.append(
                f"Invalid allocation: "
                f"{payment.payment_id} and "
                f"{invoice.invoice_id} "
                "belong to different customers"
            )

        payment_totals[payment.payment_id] += (
            allocation.allocated_amount
        )

        # Only recorded payments count toward settlement
        if payment.status == "RECORDED":

            invoice_totals[invoice.invoice_id] += (
                allocation.allocated_amount
            )

    # 8. Check payment allocation totals
    for payment in data.payments:

        allocated = payment_totals[payment.payment_id]

        if allocated > payment.amount:

            errors.append(
                f"Payment {payment.payment_id}: "
                f"Allocated amount {allocated} exceeds "
                f"payment amount {payment.amount}"
            )

        elif (
            allocated < payment.amount
            and payment.status == "RECORDED"
        ):

            unallocated = payment.amount - allocated

            warnings.append(
                f"Payment {payment.payment_id}: "
                f"Unallocated amount INR {unallocated}"
            )

    # 9. Detect excess invoice allocations
    for invoice in data.invoices:

        allocated = invoice_totals[invoice.invoice_id]

        if allocated > invoice.amount:

            warnings.append(
                f"Invoice {invoice.invoice_id}: "
                "Possible excess payment allocation"
            )

    # 10. Check missing customer contact details
    for customer in data.customers:

        if customer.email is None:

            warnings.append(
                f"Customer {customer.customer_id}: "
                "Email address is missing"
            )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "customers": len(data.customers),
            "invoices": len(data.invoices),
            "payments": len(data.payments),
            "allocations": len(data.allocations)
        }
    }