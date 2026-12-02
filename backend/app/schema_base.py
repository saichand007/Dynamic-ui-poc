"""
Building blocks shared by the widget catalog and the workflow config.

`editor(...)` adds hints (JSON Schema keys starting with "x-") that tell the
designer which input to draw for a property. They don't affect validation.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

IDENT = r"^[a-z][a-z0-9_]*$"
# Every binding starts at one of three roots:
#   item.*     fixed item fields (id, title, status, assignee, created_at)
#   data.*     the item's own JSON data (forms and editors write here)
#   sources.*  read-only values from server data sources (see data_sources.py)
PATH = r"^(item|data|sources)(\.[A-Za-z0-9_]+)+$"

Color = Literal["default", "primary", "secondary", "success", "warning", "error", "info"]


def editor(kind: str, **more: Any) -> dict[str, Any]:
    """Designer hint, e.g. Field(json_schema_extra=editor("path"))."""
    return {"x-editor": kind, **{f"x-{k.replace('_', '-')}": v for k, v in more.items()}}


class Strict(BaseModel):
    # Unknown keys are rejected, so a typo in a config fails when it is saved.
    model_config = ConfigDict(extra="forbid")


class Condition(Strict):
    """Show the widget only when this is true. Evaluated in the browser for display and on the server for actions."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "x-summary": "{path} {op} {value}",
        "examples": [{"path": "item.status", "op": "eq", "value": "pending"}],
    })

    path: str = Field(pattern=PATH, title="Data path", json_schema_extra=editor("path"))
    op: Literal["eq", "neq", "in", "not_in", "gt", "lt", "exists", "empty"] = Field("eq", title="Operator")
    value: str = Field("", title="Value", description="Compared as text. in / not_in: comma separated")


class Span(Strict):
    """How many of the 12 grid columns the widget takes, per screen size."""

    xs: int = Field(12, ge=1, le=12, title="Phone (xs)")
    md: int | None = Field(None, ge=1, le=12, title="Desktop (md)", description="Empty = same as phone")


class WidgetBase(Strict):
    id: str = Field(pattern=IDENT, title="Widget id", description="Lowercase letters, digits and _, unique on this card")
    title: str | None = Field(None, title="Title")
    span: Span = Field(default_factory=Span, title="Width")
    visible_when: list[Condition] = Field(
        default_factory=list, title="Show only when", description="All conditions must match"
    )
