"""
Server-side half of the rendering engine: data paths, conditions and form
validation. The frontend has matching implementations in
frontend/src/renderer/binding.js - keep the semantics identical.
"""
from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field, StringConstraints, create_model

from .catalog import FormField
from .schema_base import Condition

_MISSING = object()


def get_path(ctx: dict[str, Any], path: str, default: Any = None) -> Any:
    cur: Any = ctx
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return default
    return cur


def set_path(ctx: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    cur = ctx
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _is_empty(v: Any) -> bool:
    return v is None or v == "" or (isinstance(v, (list, dict)) and len(v) == 0)


def _as_text(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return "" if v is None else str(v)


def check(cond: Condition, ctx: dict[str, Any]) -> bool:
    actual = get_path(ctx, cond.path, _MISSING)
    if cond.op == "exists":
        return actual is not _MISSING and actual is not None
    if actual is _MISSING:
        actual = None
    if cond.op == "empty":
        return _is_empty(actual)
    if cond.op in ("gt", "lt"):
        try:
            a, b = float(actual), float(cond.value)
        except (TypeError, ValueError):
            return False
        return a > b if cond.op == "gt" else a < b
    text = _as_text(actual)
    if cond.op == "eq":
        return text == cond.value
    if cond.op == "neq":
        return text != cond.value
    options = [s.strip() for s in cond.value.split(",")]
    return (text in options) if cond.op == "in" else (text not in options)


def visible(conditions: list[Condition], ctx: dict[str, Any]) -> bool:
    return all(check(c, ctx) for c in conditions)


# --------------------------------------------------------------------------- #
# Dynamic form validation: config fields -> a Pydantic model at runtime
# --------------------------------------------------------------------------- #
def build_form_model(fields: list[FormField]):
    defs: dict[str, Any] = {}
    for f in fields:
        if f.kind in ("text", "textarea"):
            t: Any = Annotated[
                str,
                StringConstraints(
                    strip_whitespace=True,
                    min_length=1 if f.required else 0,
                    max_length=f.max_length,
                ),
            ]
        elif f.kind == "number":
            t = Annotated[float, Field(ge=f.min, le=f.max)]
        elif f.kind == "checkbox":
            # A required checkbox ("I confirm ...") must be ticked.
            t = Literal[True] if f.required else bool
        elif f.kind == "select":
            t = Literal[tuple(f.options)]  # type: ignore[valid-type]
        elif f.kind == "date":
            t = dt.date
        else:  # pragma: no cover - guarded by the schema
            raise ValueError(f.kind)

        if f.required:
            defs[f.name] = (t, ...)
        else:
            defs[f.name] = (t | None, None)
    return create_model(  # type: ignore[call-overload]
        "FormSubmission", __config__=ConfigDict(extra="forbid"), **defs
    )
