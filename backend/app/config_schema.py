"""
The workflow config: layout + widgets (from the catalog) + statuses + actions.

validate_config() is the ONE function that decides whether a config is OK.
The designer calls it live, saves call it, and the AI generator calls it in
its fix-up loop.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import ConfigDict, Field, ValidationError
from pydantic.json_schema import GenerateJsonSchema

from .catalog import ActionsWidget, FormWidget, MarkdownWidget, StatusWidget, Widget
from .schema_base import IDENT, Color, Strict, editor


class Action(Strict):
    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "x-summary": "{label} ({id}) → {transition_to}",
        "examples": [{"id": "approve", "label": "Approve", "color": "success"}],
    })
    id: str = Field(pattern=IDENT, title="Id")
    label: str = Field(title="Button label")
    color: Color = Field("primary", title="Colour")
    variant: Literal["contained", "outlined", "text"] = Field("contained", title="Style")
    transition_to: str | None = Field(None, title="Moves item to status", json_schema_extra=editor("status"))
    allowed_statuses: list[str] = Field(default_factory=list, title="Allowed in statuses",
                                        description="Empty = allowed in any status",
                                        json_schema_extra=editor("statusList"))
    confirm: str | None = Field(None, title="Confirmation text", description="Ask before running, with this text")


class Layout(Strict):
    """card = one card with the widgets inside; grid = every widget is its own card tile."""
    variant: Literal["card", "grid"] = Field("grid", title="Arrangement",
                                             description="grid: each widget is its own tile · card: one card with sections")


class CardSettings(Strict):
    """Everything except the widgets: edited on the designer's 'Settings' tab."""
    key: str = Field(pattern=IDENT, title="Key (permanent id)", description="e.g. expense_claim")
    name: str = Field(min_length=1, title="Name")
    description: str = Field("", title="Description", json_schema_extra=editor("textarea"))
    layout: Layout = Field(default_factory=Layout, title="Layout")
    statuses: list[str] = Field(min_length=1, title="Statuses",
                                description="Type and press Enter. The first one is the starting status.",
                                json_schema_extra=editor("stringList"))
    data_sources: list[str] = Field(default_factory=list, title="Data sources",
                                    description="Server data this card may show under sources.*",
                                    json_schema_extra=editor("dataSourceList"))
    actions: list[Action] = Field(default_factory=list, title="Actions")


class WorkflowConfig(CardSettings):
    schema_version: Literal[1] = 1
    widgets: list[Widget] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Cross-checks that per-field validation can't express
# --------------------------------------------------------------------------- #
def semantic_errors(cfg: WorkflowConfig) -> list[dict[str, Any]]:
    from .data_sources import RESOLVERS

    errors: list[dict[str, Any]] = []

    def err(loc: list[Any], msg: str) -> None:
        errors.append({"loc": loc, "msg": msg})

    def check_dupes(values: list[str], loc: list[Any], what: str) -> None:
        seen: set[str] = set()
        for i, v in enumerate(values):
            if v in seen:
                err(loc + [i], f"duplicate {what} '{v}'")
            seen.add(v)

    check_dupes([w.id for w in cfg.widgets], ["widgets"], "widget id")
    check_dupes([a.id for a in cfg.actions], ["actions"], "action id")
    check_dupes(cfg.statuses, ["statuses"], "status")

    action_ids = {a.id for a in cfg.actions}
    statuses = set(cfg.statuses)

    for i, name in enumerate(cfg.data_sources):
        if name not in RESOLVERS:
            err(["data_sources", i], f"unknown data source '{name}'")

    def check_source_path(path: str | None, loc: list[Any]) -> None:
        if path and path.startswith("sources."):
            name = path.split(".")[1]
            if name not in cfg.data_sources:
                err(loc, f"'{path}' needs data source '{name}' (add it in Settings)")

    for i, w in enumerate(cfg.widgets):
        loc = ["widgets", i]
        for j, c in enumerate(w.visible_when):
            check_source_path(c.path, loc + ["visible_when", j, "path"])
        for name in ("bind", "message_bind"):
            check_source_path(getattr(w, name, None), loc + [name])
        for name in ("items", "fields"):
            for j, sub in enumerate(getattr(w, name, []) or []):
                check_source_path(getattr(sub, "bind", None), loc + [name, j, "bind"])

        if isinstance(w, FormWidget):
            if w.submit_action not in action_ids:
                err(loc + ["submit_action"], f"unknown action '{w.submit_action}'")
            if not w.bind.startswith("data."):
                err(loc + ["bind"], "forms can only save under data.*")
            check_dupes([f.name for f in w.fields], loc + ["fields"], "field name")
            for j, f in enumerate(w.fields):
                if f.kind == "select" and not f.options:
                    err(loc + ["fields", j, "options"], "a select field needs at least one choice")
        elif isinstance(w, MarkdownWidget):
            if w.editable and not w.save_action:
                err(loc + ["save_action"], "an editable markdown widget needs a save action")
            if w.save_action and w.save_action not in action_ids:
                err(loc + ["save_action"], f"unknown action '{w.save_action}'")
            if w.editable and not w.bind.startswith("data."):
                err(loc + ["bind"], "editable text can only be saved under data.*")
        elif isinstance(w, ActionsWidget):
            for j, a in enumerate(w.actions):
                if a not in action_ids:
                    err(loc + ["actions", j], f"unknown action '{a}'")
        elif isinstance(w, StatusWidget):
            values = {s.value for s in w.styles}
            for j, s in enumerate(w.steps):
                if s not in values:
                    err(loc + ["steps", j], f"step '{s}' has no style")

    for i, a in enumerate(cfg.actions):
        if a.transition_to and a.transition_to not in statuses:
            err(["actions", i, "transition_to"], f"'{a.transition_to}' is not one of the statuses")
        for j, s in enumerate(a.allowed_statuses):
            if s not in statuses:
                err(["actions", i, "allowed_statuses", j], f"'{s}' is not one of the statuses")
    return errors


def validate_config(raw: Any) -> tuple[WorkflowConfig | None, list[dict[str, Any]]]:
    """Structural (Pydantic) + cross-checks. Returns (config, errors)."""
    try:
        cfg = WorkflowConfig.model_validate(raw)
    except ValidationError as e:
        return None, [{"loc": list(x["loc"]), "msg": x["msg"]} for x in e.errors()]
    errs = semantic_errors(cfg)
    return (None, errs) if errs else (cfg, [])


def dump(cfg: WorkflowConfig) -> dict[str, Any]:
    """Stored form: defaults filled in, empty optionals left out."""
    return cfg.model_dump(mode="json", exclude_none=True)


# --------------------------------------------------------------------------- #
# JSON Schema for the designer and the LLM
# --------------------------------------------------------------------------- #
class FormFriendlySchema(GenerateJsonSchema):
    """Render `X | None` as plain X (not required) instead of anyOf [X, null]."""

    def nullable_schema(self, schema):  # type: ignore[override]
        return self.generate_inner(schema["schema"])


def _strip_null_defaults(node: Any) -> Any:
    if isinstance(node, dict):
        return {k: _strip_null_defaults(v) for k, v in node.items() if not (k == "default" and v is None)}
    if isinstance(node, list):
        return [_strip_null_defaults(v) for v in node]
    return node


def model_schema(model: Any) -> dict[str, Any]:
    return _strip_null_defaults(model.model_json_schema(schema_generator=FormFriendlySchema))
