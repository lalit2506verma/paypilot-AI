from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
    AwareDatetime,
    StringConstraints,
    field_validator,
    model_validator
)

# Reusable type definitions
RecordID = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=50
    )
]

Money = Annotated[
    Decimal,
    Field(gt=0, max_digits=14, decimal_places=2)
]

# Convert an Excel or ISO date to a Python date
def parse_excel_date(value):
    if isinstance(value, datetime):
        if value.time() != datetime.min.time():
            raise ValueError("Date must not contain a time")

        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, str):
        return date.fromisoformat(value.strip())

    raise ValueError("Expected a date in YYYY-MM- DD format")


# Common configuration for all schemas
class ImportSchema(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )


class CustomerSchema(ImportSchema):
    customer_id: RecordID

    name: str = Field(
        min_length=1,
        max_length=200
    )

    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)


class InvoiceSchema(ImportSchema):

    invoice_id: RecordID
    customer_id: RecordID

    amount: Money

    invoice_date: date
    due_date: date

    status: Literal[
        "ACTIVE", "DRAFT", "CANCELLED"
    ]

    disputed: bool

    @field_validator(
        "invoice_date",
        "due_date",
        mode="before"
    )
    @classmethod
    def validate_dates(cls, value):
        return parse_excel_date(value)

    @model_validator(mode="after")
    def validate_invoice(self):

        if self.due_date < self.invoice_date:
            raise ValueError(
                "Due date cannot be before invoice date"
            )

        return self


class PaymentSchema(ImportSchema):

    payment_id: RecordID
    customer_id: RecordID

    amount: Money
    payment_date: date

    reference_number: str | None = Field(
        default=None,
        max_length=100
    )

    payment_mode: str = Field(
        min_length=1,
        max_length=30
    )

    status: Literal[
        "RECORDED",
        "PENDING",
        "REVERSED"
    ]

    @field_validator("payment_date", mode="before")
    @classmethod
    def validate_payment_date(cls, value):
        return parse_excel_date(value)


class PaymentAllocationSchema(ImportSchema):

    payment_id: RecordID
    invoice_id: RecordID

    allocated_amount: Money


class MetadataSchema(ImportSchema):

    source_system: Literal["EXCEL"]

    source_as_of: AwareDatetime

    schema_version: Literal[1]

    currency: Literal["INR"]

    export_type: Literal["FULL_SNAPSHOT"]


class WorkbookData(BaseModel):

    metadata: MetadataSchema

    customers: list[CustomerSchema]
    invoices: list[InvoiceSchema]
    payments: list[PaymentSchema]
    allocations: list[PaymentAllocationSchema]