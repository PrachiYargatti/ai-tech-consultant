"""One small wrapper around Claude: structured JSON, retries, cost and latency log."""
import json
import time
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from . import config

T = TypeVar("T", bound=BaseModel)

# USD per million tokens (input, output). Check the pricing page before you report costs.
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
UNSUPPORTED = {"title", "default", "minimum", "maximum", "minLength", "maxLength"}


def strict_schema(node: Any) -> Any:
    """Make a Pydantic JSON schema acceptable to Claude's structured outputs."""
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
        self.log_path = config.DB_PATH.parent / "usage.jsonl"

    @property
    def client(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            # The SDK retries rate limits and server errors with backoff.
            self._client = anthropic.AsyncAnthropic(max_retries=3, timeout=90)
        return self._client

    async def structured(self, model: str, system: str, content: Any, schema: type[T],
                         max_tokens: int = 4000) -> T:
        started = time.perf_counter()
        response = await self.client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": content}],
            extra_body={"output_config": {"format": {
                "type": "json_schema", "schema": strict_schema(schema.model_json_schema())}}},
        )
        self._log(model, response.usage.input_tokens, response.usage.output_tokens,
                  time.perf_counter() - started)
        if response.stop_reason in ("max_tokens", "refusal"):
            raise RuntimeError(f"Claude stopped early: {response.stop_reason}")
        text = "".join(block.text for block in response.content if block.type == "text")
        return schema.model_validate(json.loads(text))

    def _log(self, model: str, tokens_in: int, tokens_out: int, seconds: float) -> None:
        price_in, price_out = PRICES.get(model, (0.0, 0.0))
        row = {"model": model, "input_tokens": tokens_in, "output_tokens": tokens_out,
               "cost_usd": (tokens_in * price_in + tokens_out * price_out) / 1_000_000,
               "latency_ms": round(seconds * 1000)}
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
