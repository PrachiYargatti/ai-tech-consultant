"""Claude wrapper for this task: structured JSON, retries, cost and latency log."""
import json
import time
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from . import config

T = TypeVar("T", bound=BaseModel)
# USD per million tokens (input, output). Check the pricing page before reporting costs.
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
UNSUPPORTED = {"title", "default", "minimum", "maximum", "minLength", "maxLength"}


def strict_schema(node: Any) -> Any:
    if isinstance(node, list):
        return [strict_schema(v) for v in node]
    if not isinstance(node, dict):
        return node
    out: dict[str, Any] = {}
    for key, value in node.items():
        if key in ("properties", "$defs"):
            out[key] = {name: strict_schema(sub) for name, sub in value.items()}
        elif key not in UNSUPPORTED:
            out[key] = strict_schema(value)
    if out.get("type") == "object":
        out["additionalProperties"] = False
        out["required"] = list(out.get("properties", {}))
    return out


class LLM:
    def __init__(self) -> None:
        self._client: anthropic.AsyncAnthropic | None = None
        self.total_cost = 0.0

    async def structured(self, model: str, system: str, user: str, schema: type[T]) -> T:
        if self._client is None:
            self._client = anthropic.AsyncAnthropic(max_retries=3, timeout=120)
        started = time.perf_counter()
        response = await self._client.messages.create(
            model=model, max_tokens=8000, system=system,
            messages=[{"role": "user", "content": user}],
            extra_body={"output_config": {"format": {
                "type": "json_schema", "schema": strict_schema(schema.model_json_schema())}}},
        )
        price_in, price_out = PRICES.get(model, (0.0, 0.0))
        cost = (response.usage.input_tokens * price_in
                + response.usage.output_tokens * price_out) / 1_000_000
        self.total_cost += cost
        config.DATA.mkdir(parents=True, exist_ok=True)
        with (config.DATA / "usage.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"model": model, "cost_usd": cost, "latency_ms":
                                     round((time.perf_counter() - started) * 1000)}) + "\n")
        if response.stop_reason in ("max_tokens", "refusal"):
            raise RuntimeError(f"Claude stopped early: {response.stop_reason}")
        text = "".join(b.text for b in response.content if b.type == "text")
        return schema.model_validate(json.loads(text))
