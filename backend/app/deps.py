"""Shared FastAPI dependencies. Replace the user functions with your real auth."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException

from .config_schema import WorkflowConfig, validate_config


def current_user(x_user: str | None = Header(None)) -> str:
    return x_user or "demo-user"


def require_designer(user: str = Depends(current_user)) -> str:
    # e.g. if "workflow-designer" not in roles_of(user): raise HTTPException(403)
    return user


def validated(raw: dict) -> WorkflowConfig:
    cfg, errors = validate_config(raw)
    if cfg is None:
        raise HTTPException(422, detail={"errors": errors})
    return cfg
