"""
THE WIDGET CATALOG: the single source of truth for what a card can contain.

Each widget model here is used by:
  * save validation   - WorkflowConfig only accepts these widget types
  * the designer      - its property forms are generated from the JSON Schema
  * the AI generator  - catalog_for_llm() is built from docstrings/descriptions/examples
  * the frontend      - scripts/export_widget_types.py writes the type list, and a
                        frontend test checks every type has a React renderer

To add a widget: add a model below, add it to WIDGET_MODELS, then add a React
component to frontend/src/renderer/registry.js. See README "Adding a widget".

Docstring = when to use it (shown to people in the designer and to the LLM).
"""
from __future__ import annotations

import json
from typing import Annotated, Any, Literal, Union

from pydantic import ConfigDict, Field

from .schema_base import IDENT, PATH, Color, Strict, WidgetBase, editor


def _cfg(label: str, example: dict[str, Any] | None = None, summary: str | None = None) -> ConfigDict:
    extra: dict[str, Any] = {"x-label": label}
    if example:
        extra["examples"] = [example]
    if summary:
        extra["x-summary"] = summary
    return ConfigDict(extra="forbid", json_schema_extra=extra)


# --------------------------------------------------------------------------- #
# status
# --------------------------------------------------------------------------- #
class StatusStyle(Strict):
    model_config = _cfg("Style", {"value": "pending", "label": "Pending", "color": "warning"},
                        "{value} → {label} ({color})")
    value: str = Field(title="Value")
    label: str = Field(title="Label")
    color: Color = Field("default", title="Colour")


class StatusWidget(WidgetBase):
    """Coloured chip for a status value, with an optional message and progress stepper. Use to show where an item stands."""

    model_config = _cfg("Status display", {
        "type": "status", "id": "status", "title": "Status", "bind": "item.status",
        "styles": [{"value": "pending", "label": "Pending", "color": "warning"},
                   {"value": "approved", "label": "Approved", "color": "success"}],
    })
    type: Literal["status"] = "status"
    bind: str = Field(pattern=PATH, title="Status value path", json_schema_extra=editor("path"))
    styles: list[StatusStyle] = Field(min_length=1, title="Label and colour per value")
    steps: list[str] = Field(default_factory=list, title="Stepper (values in order)",
                             description="Shown only while the current value is one of the steps",
                             json_schema_extra=editor("statusList"))
    message_bind: str | None = Field(None, pattern=PATH, title="Message path",
                                     description="Optional text shown under the chip",
                                     json_schema_extra=editor("path"))


# --------------------------------------------------------------------------- #
# stats
# --------------------------------------------------------------------------- #
class StatItem(Strict):
    model_config = _cfg("Counter", {"label": "Open requests", "bind": "sources.access_counts.open"},
                        "{label} ← {bind}")
    label: str = Field(title="Label")
    bind: str = Field(pattern=PATH, title="Value path", json_schema_extra=editor("path"))
    color: Color = Field("default", title="Colour")
    format: Literal["number", "percent"] = Field("number", title="Format")


class StatsWidget(WidgetBase):
    """A row of big numbers. Use for counts and KPIs, e.g. open requests or failed tests."""

    model_config = _cfg("Counters", {
        "type": "stats", "id": "counts", "title": "Counts",
        "items": [{"label": "Total", "bind": "data.total"}],
    })
    type: Literal["stats"] = "stats"
    items: list[StatItem] = Field(min_length=1, title="Counters", description="One entry per number shown")


# --------------------------------------------------------------------------- #
# info
# --------------------------------------------------------------------------- #
class InfoField(Strict):
    model_config = _cfg("Field", {"label": "Requester", "bind": "data.requester"}, "{label} ← {bind}")
    label: str = Field(title="Label")
    bind: str = Field(pattern=PATH, title="Value path", json_schema_extra=editor("path"))
    format: Literal["text", "number", "date", "datetime", "chip"] = Field("text", title="Format")


class InfoWidget(WidgetBase):
    """Read-only label/value pairs in columns. Use to show details of the item."""

    model_config = _cfg("Info grid", {
        "type": "info", "id": "details", "title": "Details", "columns": 2,
        "fields": [{"label": "Owner", "bind": "item.assignee"}],
    })
    type: Literal["info"] = "info"
    columns: int = Field(2, ge=1, le=4, title="Columns")
    fields: list[InfoField] = Field(min_length=1, title="Fields")


# --------------------------------------------------------------------------- #
# markdown
# --------------------------------------------------------------------------- #
class MarkdownWidget(WidgetBase):
    """Formatted text (markdown). Read-only, or editable while its save action is allowed. Use for documents, notes, descriptions."""

    model_config = _cfg("Markdown text / editor", {
        "type": "markdown", "id": "notes", "title": "Notes", "bind": "data.notes",
    })
    type: Literal["markdown"] = "markdown"
    bind: str = Field(pattern=PATH, title="Text path", json_schema_extra=editor("path"))
    editable: bool = Field(False, title="Editable")
    save_action: str | None = Field(None, title="Save action",
                                    json_schema_extra=editor("action", show_if={"editable": [True]}))
    min_rows: int = Field(10, ge=3, le=40, title="Editor height (rows)",
                          json_schema_extra={"x-show-if": {"editable": [True]}})


# --------------------------------------------------------------------------- #
# form
# --------------------------------------------------------------------------- #
class FormField(Strict):
    model_config = _cfg("Form field", {"name": "comment", "label": "Comment", "kind": "textarea"},
                        "{label} ({kind})")
    name: str = Field(pattern=IDENT, title="Name (saved as)")
    label: str = Field(title="Label")
    kind: Literal["text", "textarea", "number", "select", "checkbox", "date"] = Field("text", title="Kind")
    required: bool = Field(False, title="Required")
    options: list[str] = Field(default_factory=list, title="Choices",
                               json_schema_extra=editor("stringList", show_if={"kind": ["select"]}))
    min: float | None = Field(None, title="Minimum", json_schema_extra={"x-show-if": {"kind": ["number"]}})
    max: float | None = Field(None, title="Maximum", json_schema_extra={"x-show-if": {"kind": ["number"]}})
    max_length: int | None = Field(None, ge=1, title="Max length",
                                   json_schema_extra={"x-show-if": {"kind": ["text", "textarea"]}})
    help_text: str | None = Field(None, title="Help text")


class FormWidget(WidgetBase):
    """Fields a person fills in, submitted with one action. Values are saved under `bind`. Use whenever someone must enter or choose something."""

    model_config = _cfg("Input form", {
        "type": "form", "id": "input", "title": "Input", "bind": "data.input",
        "fields": [{"name": "comment", "label": "Comment", "kind": "textarea"}],
        "submit_action": "submit",
    })
    type: Literal["form"] = "form"
    bind: str = Field(pattern=PATH, title="Save values under",
                      description="An object path under data.*, e.g. data.decision",
                      json_schema_extra=editor("path"))
    fields: list[FormField] = Field(min_length=1, title="Form fields")
    submit_action: str = Field(title="Submit action", json_schema_extra=editor("action"))


# --------------------------------------------------------------------------- #
# actions
# --------------------------------------------------------------------------- #
class ActionsWidget(WidgetBase):
    """A row of buttons that run actions without extra input, e.g. Approve / Reject / Retry."""

    model_config = _cfg("Action buttons", {"type": "actions", "id": "buttons", "actions": ["submit"]})
    type: Literal["actions"] = "actions"
    actions: list[str] = Field(min_length=1, title="Buttons (actions)", json_schema_extra=editor("actionList"))
    align: Literal["left", "right"] = Field("right", title="Align")


# --------------------------------------------------------------------------- #
# alert
# --------------------------------------------------------------------------- #
class AlertWidget(WidgetBase):
    """A coloured message box. Use for warnings or instructions. Shows `text`, or the value at `bind` if set (hidden when empty)."""

    model_config = _cfg("Alert box", {
        "type": "alert", "id": "note", "severity": "info", "text": "Check the details before approving.",
    })
    type: Literal["alert"] = "alert"
    severity: Literal["info", "success", "warning", "error"] = Field("info", title="Severity")
    text: str = Field("", title="Text", json_schema_extra=editor("textarea"))
    bind: str | None = Field(None, pattern=PATH, title="Text path (optional)",
                             description="If set, the text comes from the data instead",
                             json_schema_extra=editor("path"))


# --------------------------------------------------------------------------- #
# The catalog
# --------------------------------------------------------------------------- #
WIDGET_MODELS: dict[str, type[WidgetBase]] = {
    "status": StatusWidget,
    "stats": StatsWidget,
    "info": InfoWidget,
    "markdown": MarkdownWidget,
    "form": FormWidget,
    "actions": ActionsWidget,
    "alert": AlertWidget,
}

Widget = Annotated[
    Union[StatusWidget, StatsWidget, InfoWidget, MarkdownWidget, FormWidget, ActionsWidget, AlertWidget],
    Field(discriminator="type"),
]


def widget_label(model: type[WidgetBase]) -> str:
    return model.model_config["json_schema_extra"]["x-label"]  # type: ignore[index]


def widget_example(model: type[WidgetBase]) -> dict[str, Any]:
    return model.model_config["json_schema_extra"]["examples"][0]  # type: ignore[index]


def catalog_for_llm() -> str:
    """Plain-text menu of widgets for the AI prompt, generated from the models above."""
    parts = []
    for type_, model in WIDGET_MODELS.items():
        lines = [f"### {type_} ({widget_label(model)})", (model.__doc__ or "").strip()]
        for name, f in model.model_fields.items():
            if name in ("type", "id", "title", "span", "visible_when"):
                continue
            desc = f.description or f.title or ""
            lines.append(f"  - {name}{'' if f.is_required() else ' (optional)'}: {desc}")
        lines.append(f"  Example: {json.dumps(widget_example(model))}")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
