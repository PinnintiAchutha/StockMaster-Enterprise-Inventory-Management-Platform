"""Branch ORM model for multi-branch enterprise operations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.db.base import Base
from stockmaster.db.mixins import ActiveStatusMixin, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from stockmaster.models.user import User
    from stockmaster.models.warehouse import Warehouse


class Branch(Base, TimestampMixin, ActiveStatusMixin, SoftDeleteMixin):
    """Organizational branch / business unit."""

    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_headquarters: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    users: Mapped[list[User]] = relationship(back_populates="branch")
    warehouses: Mapped[list[Warehouse]] = relationship(back_populates="branch")
