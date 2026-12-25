from sqlalchemy import String, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class ImportBatch(Base):

    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True
    )

    filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    file_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False
    )

    source_system: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    source_as_of: Mapped[str] = mapped_column(
        String(40),
        nullable=False
    )

    imported_at: Mapped[str] = mapped_column(
        String(40),
        nullable=False
    )

    schema_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    summary: Mapped[dict] = mapped_column(
        JSON,
        nullable=False
    )

    warnings: Mapped[list] = mapped_column(
        JSON,
        nullable=False
    )