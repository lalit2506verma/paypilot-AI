from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path

import pytest

from openpyxl import load_workbook
from openpyxl.cell.cell import Cell

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, event, select, func
from sqlalchemy.orm import sessionmaker

from backend.app.main import app

from backend.app.database import Base, get_db

from backend.app.models import (
    Customer,
    Invoice,
    Payment,
    PaymentAllocation,
    ImportBatch
)


SAMPLE_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "sample"
    / "paypilot_sample_data.xlsx"
)


@pytest.fixture
def api_client(tmp_path):

    # Independent temporary test database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={
            "check_same_thread": False
        }
    )

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(connection, record):

        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestSession = sessionmaker(
        bind=test_engine,
        autoflush=False
    )

    Base.metadata.create_all(
        bind=test_engine
    )

    def override_get_db():

        db = TestSession()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as client:

            yield client, TestSession

    finally:

        app.dependency_overrides.pop(
            get_db, None
        )

        test_engine.dispose()


def upload(client, content):

    return client.post(
        "/api/imports/excel",
        files={
            "file": (
                "test_data.xlsx",
                content,
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            )
        }
    )


def make_updated_workbook(days=1, add_payment=True):

    workbook = load_workbook(SAMPLE_FILE)

    sheets = {
        name.casefold(): workbook[name]
        for name in workbook.sheetnames
    }

    metadata = sheets["metadata"]

    source_date: datetime | None = None

    for row in metadata.iter_rows(min_row=2):

        if row[0].value == "source_as_of":

            value_cell = row[1]

            # Ensure the cell is writable
            if not isinstance(value_cell, Cell):
                raise ValueError(
                    "source_as_of must be a normal Excel cell"
                )

            source_date = datetime.fromisoformat(
                str(value_cell.value)
            ) + timedelta(days=days)

            value_cell.value = source_date.isoformat()

            break

    # Ensure the required metadata was found
    if source_date is None:
        raise ValueError(
            "source_as_of not found in Metadata worksheet"
        )

    if add_payment:

        sheets["payments"].append([
            "PAY006",
            "C001",
            25000,
            source_date.date().isoformat(),
            "UTR006",
            "BANK_TRANSFER",
            "RECORDED"
        ])

        sheets["payment_allocations"].append([
            "PAY006",
            "INV001",
            25000
        ])

    output = BytesIO()

    workbook.save(output)

    workbook.close()

    return output.getvalue()


# Test 1: First import
def test_successful_import(api_client):

    client, TestSession = api_client

    response = upload(
        client,
        SAMPLE_FILE.read_bytes()
    )

    assert response.status_code == 201

    assert response.json()["summary"] == {
        "customers": 3,
        "invoices": 4,
        "payments": 5,
        "allocations": 5
    }

    with TestSession() as db:

        customer_count = db.scalar(
            select(func.count()).select_from(Customer)
        )

        assert customer_count == 3


# Test 2: Duplicate workbook
def test_duplicate_import(api_client):

    client, TestSession = api_client

    content = SAMPLE_FILE.read_bytes()

    first = upload(client, content)
    second = upload(client, content)

    assert first.status_code == 201
    assert second.status_code == 409

    with TestSession() as db:

        count = db.scalar(
            select(func.count()).select_from(Payment)
        )

        assert count == 5


# Test 3: Updated workbook
def test_updated_import(api_client):

    client, TestSession = api_client

    first = upload(
        client,
        SAMPLE_FILE.read_bytes()
    )

    second = upload(
        client,
        make_updated_workbook()
    )

    assert first.status_code == 201
    assert second.status_code == 201

    assert second.json()["import_id"] == 2

    with TestSession() as db:

        invoice_count = db.scalar(
            select(func.count()).select_from(Invoice)
        )

        payment_count = db.scalar(
            select(func.count()).select_from(Payment)
        )

        batch_count = db.scalar(
            select(func.count()).select_from(ImportBatch)
        )

        allocated_amount = db.scalar(
            select(
                func.sum(
                    PaymentAllocation.allocated_amount_paise
                )
            ).where(
                PaymentAllocation.invoice_id == "INV001"
            )
        )

        assert invoice_count == 4
        assert payment_count == 6
        assert batch_count == 2
        assert allocated_amount == 5000000


# Test 4: Reject older workbook
def test_reject_older_snapshot(api_client):

    client, TestSession = api_client

    first = upload(
        client,
        SAMPLE_FILE.read_bytes()
    )

    older = upload(
        client,
        make_updated_workbook(
            days=-1,
            add_payment=False
        )
    )

    assert first.status_code == 201
    assert older.status_code == 409


# Test 5: Invalid workbook
def test_invalid_workbook(api_client):

    client, TestSession = api_client

    response = upload(
        client,
        b"This is not an Excel file"
    )

    assert response.status_code == 400

    with TestSession() as db:

        count = db.scalar(
            select(func.count()).select_from(Customer)
        )

        assert count == 0