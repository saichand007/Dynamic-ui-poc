"""Queue items: list, view (config + data + sources) and actions. Plus the designer preview."""
from __future__ import annotations

import copy
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..actions import ActionError, ItemState, apply_action
from ..catalog import StatusWidget
from ..config_schema import WorkflowConfig
from ..data_sources import resolve_sources
from ..db import get_db
from ..deps import current_user, validated
from ..models import WorkflowItem, WorkflowItemEvent, WorkflowType, iso, utcnow

router = APIRouter(prefix="/api", tags=["items"])


class ActionBody(BaseModel):
    source_widget: str | None = None
    values: dict[str, Any] = Field(default_factory=dict)


class NewItemBody(BaseModel):
    workflow_type: str
    title: str
    data: dict[str, Any] = Field(default_factory=dict)


class PreviewActionBody(ActionBody):
    config: dict[str, Any]
    sample: dict[str, Any]
    action_id: str


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _config(db: Session, key: str) -> tuple[WorkflowConfig, int]:
    t = db.get(WorkflowType, key)
    if not t:
        raise HTTPException(404, f"unknown workflow type '{key}'")
    return WorkflowConfig.model_validate(t.config), t.revision


def _state(item: WorkflowItem, cfg: WorkflowConfig, db: Session) -> ItemState:
    state = ItemState(id=item.id, workflow_type=item.workflow_type, title=item.title, status=item.status,
                      assignee=item.assignee, created_at=iso(item.created_at),
                      data=copy.deepcopy(item.data or {}))
    state.sources = resolve_sources(cfg.data_sources, state.context(), db)
    return state


def _view(item: WorkflowItem, db: Session) -> dict[str, Any]:
    cfg, revision = _config(db, item.workflow_type)
    ctx = _state(item, cfg, db).context()
    return {"config": cfg.model_dump(mode="json", exclude_none=True), "revision": revision, **ctx}


def _status_style(cfg: WorkflowConfig, status: str) -> dict[str, str]:
    """The queue list uses the card's own status widget for its chips."""
    for w in cfg.widgets:
        if isinstance(w, StatusWidget) and w.bind == "item.status":
            for s in w.styles:
                if s.value == status:
                    return {"label": s.label, "color": s.color}
    return {"label": status.replace("_", " ").capitalize(), "color": "default"}


def _http(e: ActionError) -> HTTPException:
    return HTTPException(e.status, detail={"errors": e.errors, "message": e.message} if e.errors else e.message)


# --------------------------------------------------------------------------- #
# endpoints
# --------------------------------------------------------------------------- #
@router.get("/items")
def list_items(workflow_type: str | None = None, db: Session = Depends(get_db)):
    q = select(WorkflowItem).order_by(WorkflowItem.created_at.desc())
    if workflow_type:
        q = q.where(WorkflowItem.workflow_type == workflow_type)
    configs: dict[str, WorkflowConfig] = {}
    out = []
    for item in db.execute(q).scalars():
        if item.workflow_type not in configs:
            configs[item.workflow_type] = _config(db, item.workflow_type)[0]
        cfg = configs[item.workflow_type]
        out.append({"id": item.id, "title": item.title, "status": item.status,
                    "status_style": _status_style(cfg, item.status), "workflow_type": item.workflow_type,
                    "workflow_name": cfg.name, "assignee": item.assignee,
                    "created_at": iso(item.created_at)})
    return out


@router.post("/items", status_code=201)
def create_item(body: NewItemBody, user: str = Depends(current_user), db: Session = Depends(get_db)):
    cfg, _ = _config(db, body.workflow_type)
    count = len(db.execute(select(WorkflowItem.id)).all())
    item = WorkflowItem(id=f"WF-{1001 + count}", workflow_type=cfg.key, title=body.title,
                        status=cfg.statuses[0], assignee=user, data=body.data)
    db.add(item)
    db.commit()
    return _view(item, db)


@router.get("/items/{item_id}/view")
def view_item(item_id: str, db: Session = Depends(get_db)):
    """Everything a card needs: the config, the item, its data and its data-source values."""
    item = db.get(WorkflowItem, item_id)
    if not item:
        raise HTTPException(404, "item not found")
    return _view(item, db)


@router.post("/items/{item_id}/actions/{action_id}")
def run_action(item_id: str, action_id: str, body: ActionBody,
               user: str = Depends(current_user), db: Session = Depends(get_db)):
    # Lock the row so two clicks on the same item can't interleave (no-op on SQLite).
    item = db.execute(select(WorkflowItem).where(WorkflowItem.id == item_id).with_for_update()).scalar_one_or_none()
    if not item:
        raise HTTPException(404, "item not found")
    cfg, revision = _config(db, item.workflow_type)
    state = _state(item, cfg, db)
    try:
        result = apply_action(state, cfg, action_id, body.source_widget, body.values)
    except ActionError as e:
        db.rollback()
        raise _http(e) from e
    item.data = state.data            # new object -> SQLAlchemy sees the change
    item.status = state.status
    item.updated_at = utcnow()
    db.add(WorkflowItemEvent(item_id=item.id, action=action_id, actor=user, from_status=result.from_status,
                             to_status=result.to_status, values=result.values, config_revision=revision))
    db.commit()
    return _view(item, db)


@router.get("/items/{item_id}/events")
def item_events(item_id: str, db: Session = Depends(get_db)):
    rows = db.execute(select(WorkflowItemEvent).where(WorkflowItemEvent.item_id == item_id)
                      .order_by(WorkflowItemEvent.at)).scalars()
    return [{"action": e.action, "actor": e.actor, "from": e.from_status, "to": e.to_status,
             "values": e.values, "config_revision": e.config_revision, "at": iso(e.at)} for e in rows]


@router.post("/preview/action")
def preview_action(body: PreviewActionBody):
    """Designer preview: run the real rules on a throwaway copy of the sample data. Nothing is saved."""
    cfg = validated(body.config)
    state = ItemState.from_sample(cfg, body.sample)
    try:
        apply_action(state, cfg, body.action_id, body.source_widget, body.values)
    except ActionError as e:
        raise _http(e) from e
    return {"sample": state.context()}
