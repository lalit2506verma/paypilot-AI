from pathlib import Path

from openpyxl import load_workbook
from pydantic import ValidationError

from backend.app.schemas.import_schemas import (
    CustomerSchema,
    InvoiceSchema,
    PaymentSchema,
    PaymentAllocationSchema,
    MetadataSchema,
    WorkbookData
)

from typing import BinaryIO


class ExcelValidationError(ValueError):

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


# Expected worksheet names and columns
SHEET_CONFIG = {

    "Customers": (
        CustomerSchema,
        [
            "customer_id",
            "name",
            "email",
            "phone"
        ]
    ),

    "Invoices": (
        InvoiceSchema,
        [
            "invoice_id",
            "customer_id",
            "amount",
            "invoice_date",
            "due_date",
            "status",
            "disputed"
        ]
    ),

    "Payments": (
        PaymentSchema,
        [
            "payment_id",
            "customer_id",
            "amount",
            "payment_date",
            "reference_number",
            "payment_mode",
            "status"
        ]
    ),

    "Payment_Allocations": (
        PaymentAllocationSchema,
        [
            "payment_id",
            "invoice_id",
            "allocated_amount"
        ]
    )
}


def normalize_value(value):

    if isinstance(value, str):

        value = value.strip()

        if value == "":
            return None

    return value


def read_sheet(worksheet, expected_headers):

    rows = worksheet.iter_rows()

    first_row = next(rows, None)

    if first_row is None:
        raise ExcelValidationError([
            f"{worksheet.title}: Worksheet is empty"
        ])

    headers = [
        str(cell.value).strip().lower()
        if cell.value is not None else ""
        for cell in first_row
    ]

    # Check that the sheet has the expected columns
    if (
        len(headers) != len(set(headers))
        or set(headers) != set(expected_headers)
    ):
        raise ExcelValidationError([
            f"{worksheet.title}: Invalid headers. "
            f"Expected: {expected_headers}. "
            f"Received: {headers}"
        ])

    records = []
    errors = []

    for row_number, row in enumerate(rows, start=2):

        values = [
            normalize_value(cell.value)
            for cell in row
        ]

        # Ignore completely empty rows
        if all(value is None for value in values):
            continue

        # Reject Excel formulas
        if any(cell.data_type == "f" for cell in row):

            errors.append(
                f"{worksheet.title}, row {row_number}: "
                "Excel formulas are not allowed"
            )

            continue

        record = dict(zip(headers, values))

        records.append((row_number, record))

    if errors:
        raise ExcelValidationError(errors)

    return records


def validate_sheet(worksheet, schema, headers):

    records = read_sheet(
        worksheet,
        headers
    )

    validated_records = []
    errors = []

    for row_number, record in records:

        try:

            validated = schema.model_validate(record)

            validated_records.append(validated)

        except ValidationError as exc:

            for error in exc.errors():

                field = ".".join(
                    str(part) for part in error["loc"]
                )

                errors.append(
                    f"{worksheet.title}, row {row_number}, "
                    f"field {field or 'record'}: "
                    f"{error['msg']}"
                )

    if errors:
        raise ExcelValidationError(errors)

    return validated_records


def read_metadata(worksheet):

    rows = read_sheet(
        worksheet,
        ["field", "value"]
    )

    metadata = {}

    for row_number, record in rows:

        field = record["field"]
        value = record["value"]

        if not isinstance(field, str):
            raise ExcelValidationError([
                f"Metadata, row {row_number}: Invalid field"
            ])

        if field in metadata:
            raise ExcelValidationError([
                f"Metadata: Duplicate field '{field}'"
            ])

        metadata[field] = value

    try:
        return MetadataSchema.model_validate(metadata)

    except ValidationError as exc:

        raise ExcelValidationError([
            f"Metadata: {error['loc']} - {error['msg']}"
            for error in exc.errors()
        ]) from exc


def read_excel(file_path: str | Path | BinaryIO) -> WorkbookData:

    workbook = load_workbook(
        filename=file_path,
        read_only=True,
        data_only=False
    )

    try:

        required_sheets = set(SHEET_CONFIG) | {"Metadata"}

        # Map lowercase sheet names to their original names
        sheet_mapping = {
            name.casefold(): name
            for name in workbook.sheetnames
        }

        # Check required worksheets without case sensitivity
        missing_sheets = {
            name for name in required_sheets
            if name.casefold() not in sheet_mapping
        }

        if missing_sheets:
            raise ExcelValidationError([
                f"Missing worksheets: "
                f"{', '.join(sorted(missing_sheets))}"
            ])

        metadata = read_metadata(
            workbook[sheet_mapping["metadata"]]
        )

        result = {}

        for sheet_name, config in SHEET_CONFIG.items():

            schema, headers = config

            result[sheet_name] = validate_sheet(
                workbook[sheet_mapping[sheet_name.casefold()]],
                schema,
                headers
            )

        return WorkbookData(
            metadata=metadata,
            customers=result["Customers"],
            invoices=result["Invoices"],
            payments=result["Payments"],
            allocations=result["Payment_Allocations"]
        )

    finally:
        workbook.close()