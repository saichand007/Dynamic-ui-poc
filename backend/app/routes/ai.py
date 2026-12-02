"""Generate a config with AI, or edit one with an instruction. Results are NOT saved:
the designer shows them and a person reviews and saves."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import ai
from ..db import get_db
from ..deps import require_designer
from ..llm import LLMClient, get_llm
from ..models import WorkflowTemplate

router = APIRouter(prefix="/api/ai", tags=["ai"])


class GenerateBody(BaseModel):
    description: str = Field(min_length=5)
    key: str
    name: str
    template_id: str | None = None


class EditBody(BaseModel):
    config: dict[str, Any]
    instruction: str = Field(min_length=3)


def _need(llm: LLMClient | None) -> LLMClient:
    if llm is None:
        raise HTTPException(503, "AI is not configured. Set ANTHROPIC_API_KEY on the backend.")
    return llm


@router.get("/status")
def status(llm: LLMClient | None = Depends(get_llm)):
    return {"enabled": llm is not None, "provider": getattr(llm, "name", None)}


@router.post("/generate")
def generate(body: GenerateBody, _user: str = Depends(require_designer),
             llm: LLMClient | None = Depends(get_llm), db: Session = Depends(get_db)):
    template = db.get(WorkflowTemplate, body.template_id).config if body.template_id else None
    cfg, errors, attempts = ai.generate_config(_need(llm), body.description, body.key, body.name, template)
    if cfg is None:
        raise HTTPException(422, detail={"errors": errors, "message": f"The AI couldn't produce a valid config in {attempts} tries"})
    return {"config": cfg.model_dump(mode="json", exclude_none=True), "attempts": attempts}


@router.post("/edit")
def edit(body: EditBody, _user: str = Depends(require_designer), llm: LLMClient | None = Depends(get_llm)):
    cfg, errors, attempts = ai.edit_config(_need(llm), body.config, body.instruction)
    if cfg is None:
        raise HTTPException(422, detail={"errors": errors, "message": f"The AI couldn't produce a valid config in {attempts} tries"})
    return {"config": cfg.model_dump(mode="json", exclude_none=True), "attempts": attempts}
