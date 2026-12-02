"""What the designer needs to know: widgets, settings fields, data sources, templates."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..catalog import WIDGET_MODELS, widget_example, widget_label
from ..config_schema import CardSettings, model_schema
from ..data_sources import data_sources_catalog
from ..db import get_db
from ..models import WorkflowTemplate

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/catalog")
def catalog():
    """The widget catalog. The designer builds its property forms from `schema`."""
    return {
        "widgets": [
            {"type": t, "label": widget_label(m), "description": (m.__doc__ or "").strip(),
             "schema": model_schema(m), "example": widget_example(m)}
            for t, m in WIDGET_MODELS.items()
        ],
        "settings_schema": model_schema(CardSettings),
        "data_sources": data_sources_catalog(),
    }


@router.get("/templates")
def list_templates(db: Session = Depends(get_db)):
    return [{"id": t.id, "name": t.name, "description": t.description}
            for t in db.execute(select(WorkflowTemplate)).scalars()]


@router.get("/templates/{template_id}")
def get_template(template_id: str, db: Session = Depends(get_db)):
    t = db.get(WorkflowTemplate, template_id)
    if not t:
        raise HTTPException(404, "template not found")
    return {"id": t.id, "name": t.name, "description": t.description, "config": t.config}
