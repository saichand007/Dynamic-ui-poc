"""
AI config generation: the LLM writes the SAME config people edit.

How it knows what's available:
  * catalog_for_llm()        - widget menu built from the catalog models
  * data_sources_for_llm()   - server data it may bind to (sources.*)
  * a template as an example - closest starting point
  * the JSON Schema          - passed as the tool's input schema

Whatever comes back is checked with validate_config(), the same validator the
designer uses. Errors are sent back to the model to fix (up to N attempts).
Nothing is saved here: the designer shows the result and a person saves it.
"""
from __future__ import annotations

import json
from typing import Any

from .catalog import catalog_for_llm
from .config_schema import WorkflowConfig, model_schema, validate_config
from .data_sources import data_sources_for_llm
from .llm import LLMClient

TOOL = "save_workflow_config"

SYSTEM = f"""You design workflow cards for a React + Material UI app.
A card is described by a JSON config. You never write code or HTML: you pick
widgets from the catalog below and fill in their properties.

## Widget catalog (use ONLY these widget types)
{catalog_for_llm()}

## Data you can show
Bindings are dot paths:
  item.id, item.title, item.status, item.assignee, item.created_at   (fixed fields)
  data.<anything>                                                    (the item's own data; forms save here)
  sources.<source>.<field>                                           (server data sources, read-only)
Server data sources (list the ones you use in "data_sources"):
{data_sources_for_llm()}

## Rules
- ids and keys: lowercase letters, digits and underscores.
- "statuses": the first status is where new items start.
- Every button belongs to an action in "actions"; forms submit one action.
- Use "allowed_statuses" and "transition_to" so buttons only show when they make sense.
- Use "visible_when" to hide forms once they are no longer needed.
- layout.variant "grid" = each widget is its own card tile; "card" = one card with sections.
- span.xs / span.md are columns out of 12 (xs = phone, md = desktop).
- Prefer a few clear widgets over many small ones.
Always answer by calling the {TOOL} tool with the complete config."""


def _schema() -> dict[str, Any]:
    return model_schema(WorkflowConfig)


def _run(llm: LLMClient, first_message: str, attempts: int, must_keep_key: str | None = None
         ) -> tuple[WorkflowConfig | None, list[dict[str, Any]], int]:
    messages: list[dict[str, Any]] = [{"role": "user", "content": first_message}]
    errors: list[dict[str, Any]] = []
    for attempt in range(1, attempts + 1):
        raw = llm.generate_json(SYSTEM, messages, _schema(), TOOL)
        cfg, errors = validate_config(raw)
        if cfg and must_keep_key and cfg.key != must_keep_key:
            cfg, errors = None, [{"loc": ["key"], "msg": f"key must stay '{must_keep_key}'"}]
        if cfg:
            return cfg, [], attempt
        problems = "\n".join(f"- {'.'.join(map(str, e['loc']))}: {e['msg']}" for e in errors)
        messages += [
            {"role": "assistant", "content": f"Proposed config:\n{json.dumps(raw)}"},
            {"role": "user", "content": f"That config has problems:\n{problems}\n"
                                        f"Fix them and call {TOOL} with the complete corrected config."},
        ]
    return None, errors, attempts


def generate_config(llm: LLMClient, description: str, key: str, name: str,
                    template: dict[str, Any] | None, attempts: int = 3):
    example = f"\n\nA template to start from:\n{json.dumps(template)}" if template else ""
    msg = (f"Design a workflow card.\nkey: {key}\nname: {name}\n"
           f"What it is for:\n{description}{example}")
    return _run(llm, msg, attempts)


def edit_config(llm: LLMClient, config: dict[str, Any], instruction: str, attempts: int = 3):
    msg = (f"Here is the current config:\n{json.dumps(config)}\n\n"
           f"Change it as follows, keeping everything else the same (same key):\n{instruction}")
    return _run(llm, msg, attempts, must_keep_key=config.get("key"))
