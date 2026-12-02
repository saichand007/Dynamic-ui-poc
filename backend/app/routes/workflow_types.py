"""Workflow types: one config each, edited in place with a revision check."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config_schema import dump, validate_config
from ..db import get_db
from ..deps import require_designer, validated
from ..models import WorkflowType, iso, utcnow

router = APIRouter(prefix="/api/workflow-types", tags=["workflow types"])


class ConfigBody(BaseModel):
    config: dict[str, Any]


class UpdateBody(ConfigBody):
    revision: int  # the revision the editor loaded


def summary(t: WorkflowType) -> dict[str, Any]:
    return {"key": t.key, "name": t.name, "description": t.config.get("description", ""),
            "revision": t.revision, "updated_by": t.updated_by, "updated_at": iso(t.updated_at)}


@router.get("")
def list_types(db: Session = Depends(get_db)):
    return [summary(t) for t in db.execute(select(WorkflowType).order_by(WorkflowType.name)).scalars()]


@router.get("/{key}")
def get_type(key: str, db: Session = Depends(get_db)):
    t = db.get(WorkflowType, key)
    if not t:
        raise HTTPException(404, f"unknown workflow type '{key}'")
    return {**summary(t), "config": t.config}


@router.post("/validate")
def validate(body: ConfigBody):
    cfg, errors = validate_config(body.config)
    return {"valid": cfg is not None, "errors": errors}


@router.post("", status_code=201)
def create_type(body: ConfigBody, user: str = Depends(require_designer), db: Session = Depends(get_db)):
    cfg = validated(body.config)
    if db.get(WorkflowType, cfg.key):
        raise HTTPException(409, f"workflow type '{cfg.key}' already exists")
    t = WorkflowType(key=cfg.key, name=cfg.name, config=dump(cfg), updated_by=user)
    db.add(t)
    db.commit()
    return {**summary(t), "config": t.config}


@router.put("/{key}")
def update_type(key: str, body: UpdateBody, user: str = Depends(require_designer), db: Session = Depends(get_db)):
    cfg = validated(body.config)
    if cfg.key != key:
        raise HTTPException(422, detail={"errors": [{"loc": ["key"], "msg": "the key can't change"}]})
    # Compare-and-set: only succeeds if nobody saved since this editor loaded the config.
    result = db.execute(
        update(WorkflowType)
        .where(WorkflowType.key == key, WorkflowType.revision == body.revision)
        .values(config=dump(cfg), name=cfg.name, revision=WorkflowType.revision + 1,
                updated_by=user, updated_at=utcnow())
    )
    if result.rowcount == 0:
        db.rollback()
        if not db.get(WorkflowType, key):
            raise HTTPException(404, f"unknown workflow type '{key}'")
        raise HTTPException(409, "Someone else saved this workflow type after you opened it. Reload to see their changes.")
    db.commit()
    t = db.get(WorkflowType, key)
    db.refresh(t)
    return {**summary(t), "config": t.config}
