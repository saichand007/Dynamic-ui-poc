"""
LLM client used by the AI config generator.

Provider-neutral interface + an Anthropic implementation. To use another
provider, implement `generate_json` (any tool-calling / structured-output
API works) and return it from get_llm().

Enable with:  export ANTHROPIC_API_KEY=...   (optional: LLM_MODEL=claude-sonnet-5-5)
"""
from __future__ import annotations

import os
from typing import Any, Protocol


class LLMClient(Protocol):
    name: str

    def generate_json(self, system: str, messages: list[dict[str, Any]],
                      schema: dict[str, Any], tool_name: str) -> dict[str, Any]:
        """Return a JSON object shaped like `schema`."""
        ...


class AnthropicClient:
    def __init__(self, model: str | None = None):
        import anthropic  # imported lazily so the app runs without the package

        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("LLM_MODEL", "claude-sonnet-5-5")
        self.name = f"anthropic:{self.model}"

    def generate_json(self, system, messages, schema, tool_name):
        # Forcing the tool makes the model answer with arguments shaped like the schema.
        response = self.client.messages.create(
            model=self.model,
            max_tokens=8000,
            system=system,
            tools=[{
                "name": tool_name,
                "description": "Save the complete workflow card config.",
                "input_schema": schema,
            }],
            tool_choice={"type": "tool", "name": tool_name},
            messages=messages,
        )
        block = next(b for b in response.content if b.type == "tool_use")
        return dict(block.input)


def get_llm() -> LLMClient | None:
    """FastAPI dependency. Tests override it with a fake client."""
    if os.getenv("ANTHROPIC_API_KEY"):
        return AnthropicClient()
    return None
