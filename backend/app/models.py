"""
Tables. One config per workflow type, edited in place (no versioning).

`revision` is NOT versioning: it only stops two people overwriting each
other's work. A save says "I edited revision 7"; if the row is already at 8,
the save is rejected with 409 and the user reloads.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base, JsonType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    """ISO string with timezone. SQLite drops the zone, so treat naive values as UTC."""
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


class WorkflowTemplate(Base):
    """Starter configs offered when creating a new workflow type."""
    __tablename__ = "workflow_template"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    config: Mapped[dict[str, Any]] = mapped_column(JsonType)


class WorkflowType(Base):
    __tablename__ = "workflow_type"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    config: Mapped[dict[str, Any]] = mapped_column(JsonType)
    revision: Mapped[int] = mapped_column(default=1)
    updated_by: Mapped[str] = mapped_column(String(200), default="system")
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)


class WorkflowItem(Base):
    __tablename__ = "workflow_item"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    workflow_type: Mapped[str] = mapped_column(ForeignKey("workflow_type.key"))
    title: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(64))
    assignee: Mapped[str | None] = mapped_column(String(200), nullable=True)
    data: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (Index("ix_item_type_status", "workflow_type", "status"),)


class WorkflowItemEvent(Base):
    """Audit trail: who ran which action, with which values."""
    __tablename__ = "workflow_item_event"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("workflow_item.id"))
    action: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(200))
    from_status: Mapped[str] = mapped_column(String(64))
    to_status: Mapped[str] = mapped_column(String(64))
    values: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    config_revision: Mapped[int] = mapped_column()
    at: Mapped[datetime] = mapped_column(default=utcnow)
