from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(
        String(50), 
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True 
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True
    )