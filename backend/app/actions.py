"""
Running an action (a button click). The server is the authority: it re-checks
everything the browser showed or hid, then changes the item.

Used by the real item endpoint AND the designer preview, so the rules are
the same in both places.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from . import engine
from .catalog import FormWidget, MarkdownWidget
from .config_schema import WorkflowConfig


class ActionError(Exception):
    def __init__(self, status: int, message: str, errors: list[dict] | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.errors = errors or []   # [{"loc": [field], "msg": "..."}] for form fields


@dataclass
class ItemState:
    """An item as the rules see it: fixed fields, its data, and data-source values."""
    id: str
    workflow_type: str
    title: str
    status: str
    assignee: str | None = None
    created_at: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    sources: dict[str, Any] = field(default_factory=dict)

    def context(self) -> dict[str, Any]:
        return {
            "item": {"id": self.id, "workflow_type": self.workflow_type, "title": self.title,
                     "status": self.status, "assignee": self.assignee, "created_at": self.created_at},
            "data": self.data,
            "sources": self.sources,
        }

    @classmethod
    def from_sample(cls, cfg: WorkflowConfig, sample: dict[str, Any]) -> ItemState:
        meta = sample.get("item", {})
        return cls(
            id=meta.get("id", "PREVIEW-1"), workflow_type=cfg.key, title=meta.get("title", "Sample item"),
            status=meta.get("status", cfg.statuses[0]), assignee=meta.get("assignee"),
            created_at=meta.get("created_at", datetime.now(timezone.utc).isoformat()),
            data=copy.deepcopy(sample.get("data", {})), sources=copy.deepcopy(sample.get("sources", {})),
        )


@dataclass
class ActionResult:
    from_status: str
    to_status: str
    values: dict[str, Any]


def _friendly(err: dict) -> str:
    kind = err.get("type", "")
    if kind in ("missing", "string_too_short") or err.get("input") in (None, ""):
        return "Required"
    if kind == "literal_error":
        return "Choose one of the options"
    if kind.startswith("date"):
        return "Enter a valid date"
    if kind.startswith("float"):
        return "Enter a number"
    if kind == "string_too_long":
        return "Too long"
    return err["msg"]


def is_allowed(cfg: WorkflowConfig, action_id: str, status: str) -> bool:
    a = next((x for x in cfg.actions if x.id == action_id), None)
    return bool(a) and (not a.allowed_statuses or status in a.allowed_statuses)


def apply_action(state: ItemState, cfg: WorkflowConfig, action_id: str,
                 source_widget: str | None, values: dict[str, Any]) -> ActionResult:
    action = next((a for a in cfg.actions if a.id == action_id), None)
    if not action:
        raise ActionError(404, f"Unknown action '{action_id}'")
    if not is_allowed(cfg, action_id, state.status):
        raise ActionError(409, f"'{action.label}' isn't allowed while the status is '{state.status}'")

    ctx = state.context()
    writes: list[tuple[str, Any]] = []
    saved_values: dict[str, Any] = {}

    if source_widget:
        widget = next((w for w in cfg.widgets if w.id == source_widget), None)
        if widget is None:
            raise ActionError(404, f"Unknown widget '{source_widget}'")
        if not engine.visible(widget.visible_when, ctx):
            raise ActionError(409, f"'{widget.title or widget.id}' isn't available right now")

        if isinstance(widget, FormWidget):
            if widget.submit_action != action_id:
                raise ActionError(422, "This form doesn't submit that action")
            kinds = {f.name: f.kind for f in widget.fields}
            unknown = set(values) - set(kinds)
            if unknown:
                raise ActionError(422, f"Unknown fields: {', '.join(sorted(unknown))}")
            cleaned = {k: (None if v == "" and kinds[k] not in ("text", "textarea") else v) for k, v in values.items()}
            try:
                validated = engine.build_form_model(widget.fields).model_validate(cleaned)
            except ValidationError as e:
                raise ActionError(422, "Please fix the highlighted fields",
                                  [{"loc": list(x["loc"]), "msg": _friendly(x)} for x in e.errors()]) from e
            saved_values = validated.model_dump(mode="json")
            current = engine.get_path(ctx, widget.bind) or {}
            writes.append((widget.bind, {**current, **saved_values}))

        elif isinstance(widget, MarkdownWidget):
            if not widget.editable or widget.save_action != action_id:
                raise ActionError(422, "This text isn't editable with that action")
            text = values.get("value")
            if not isinstance(text, str) or len(text) > 100_000:
                raise ActionError(422, "Invalid text", [{"loc": ["value"], "msg": "Invalid text"}])
            saved_values = {"value": text}
            writes.append((widget.bind, text))
        else:
            raise ActionError(422, "This widget doesn't submit values")
    elif values:
        raise ActionError(422, "Values can only come from a form or an editor")

    for path, value in writes:
        root, rest = path.split(".", 1)
        if root != "data":  # also guaranteed by validate_config
            raise ActionError(422, "Can only write under data.*")
        engine.set_path(state.data, rest, value)

    previous = state.status
    if action.transition_to:
        state.status = action.transition_to
    return ActionResult(from_status=previous, to_status=state.status, values=saved_values)
