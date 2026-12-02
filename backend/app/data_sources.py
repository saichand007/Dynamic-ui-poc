"""
Server data sources: named Python functions that supply extra read-only data
to a card (counts, lookups, data from other services).

A config only lists source NAMES ("data_sources": ["access_counts"]) and binds
to their fields ("sources.access_counts.open"). The code lives here, written by
developers. Never put SQL or code in a config.

To add one: write a function (ctx, db) -> dict and register it in RESOLVERS
with a description, the fields it returns and an example (used by the designer
preview and the AI generator).
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)

Context = dict[str, Any]  # {"item": {...}, "data": {...}}


@dataclass(frozen=True)
class Resolver:
    fn: Callable[[Context, Session], dict[str, Any]]
    description: str
    returns: dict[str, str]          # field -> type, for people and the LLM
    example: dict[str, Any]          # sample output for previews


# --------------------------------------------------------------------------- #
# Example resolvers
# --------------------------------------------------------------------------- #
def _access_counts(ctx: Context, db: Session) -> dict[str, Any]:
    from .models import WorkflowItem

    system = ctx["data"].get("system")
    rows = db.execute(select(WorkflowItem).where(WorkflowItem.workflow_type == ctx["item"]["workflow_type"])).scalars()
    same = [r for r in rows if (r.data or {}).get("system") == system]
    month_ago = datetime.now(timezone.utc) - timedelta(days=30)

    def aware(d: datetime) -> datetime:
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

    members = {"Snowflake": 212, "GitHub": 340, "Salesforce": 96}.get(system or "", 0)
    return {
        "open": sum(1 for r in same if r.status == "pending"),
        "approved_30d": sum(1 for r in same if r.status == "approved" and aware(r.updated_at) >= month_ago),
        "members": members,
    }


_DIRECTORY = {
    "Maria Lopez": {"department": "Finance", "manager": "Ken Ito", "location": "New York"},
    "Tom Becker": {"department": "Platform", "manager": "Ana Diaz", "location": "Berlin"},
    "Priya Shah": {"department": "Security", "manager": "Leo Martin", "location": "London"},
}


def _requester_profile(ctx: Context, db: Session) -> dict[str, Any]:
    person = ctx["data"].get("requester") or ctx["data"].get("author") or ""
    return _DIRECTORY.get(person, {"department": "Unknown", "manager": "Unknown", "location": "Unknown"})


def _item_count_in_type(ctx: Context, db: Session) -> dict[str, Any]:
    from .models import WorkflowItem

    rows = db.execute(
        select(WorkflowItem.status, func.count()).where(WorkflowItem.workflow_type == ctx["item"]["workflow_type"])
        .group_by(WorkflowItem.status)
    ).all()
    by_status = {status: n for status, n in rows}
    return {"total": sum(by_status.values()), "by_status": by_status}


RESOLVERS: dict[str, Resolver] = {
    "access_counts": Resolver(
        _access_counts,
        "Access-request counts for the system named in data.system",
        {"open": "int", "approved_30d": "int", "members": "int"},
        {"open": 4, "approved_30d": 17, "members": 212},
    ),
    "requester_profile": Resolver(
        _requester_profile,
        "Directory profile of the person in data.requester (or data.author)",
        {"department": "str", "manager": "str", "location": "str"},
        {"department": "Finance", "manager": "Ken Ito", "location": "New York"},
    ),
    "type_totals": Resolver(
        _item_count_in_type,
        "How many items of this workflow type exist, in total and per status",
        {"total": "int", "by_status": "object (status -> int)"},
        {"total": 12, "by_status": {"open": 5, "done": 7}},
    ),
}


def resolve_sources(names: list[str], ctx: Context, db: Session) -> dict[str, Any]:
    """Run the sources a config asks for. One failing source doesn't break the card."""
    out: dict[str, Any] = {}
    for name in names:
        r = RESOLVERS.get(name)
        if not r:
            continue
        try:
            out[name] = r.fn(ctx, db)
        except Exception:  # noqa: BLE001 - a broken source shows "—", not a 500
            log.exception("data source %s failed", name)
            out[name] = {}
    return out


def example_sources(names: list[str]) -> dict[str, Any]:
    return {n: RESOLVERS[n].example for n in names if n in RESOLVERS}


def data_sources_catalog() -> list[dict[str, Any]]:
    return [{"name": n, "description": r.description, "returns": r.returns, "example": r.example}
            for n, r in RESOLVERS.items()]


def data_sources_for_llm() -> str:
    return "\n".join(
        f"- {n}: {r.description}. Bind as " + ", ".join(f"sources.{n}.{f} ({t})" for f, t in r.returns.items())
        for n, r in RESOLVERS.items()
    )
