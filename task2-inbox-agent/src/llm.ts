import { appendFileSync, mkdirSync } from "node:fs";
import Anthropic from "@anthropic-ai/sdk";
import { z } from "zod";

// USD per million tokens (input, output). Check the pricing page before reporting costs.
const PRICES: Record<string, [number, number]> = {
  "claude-sonnet-5-5": [2, 10],
  "claude-haiku-5-5": [0.1, 0.5],
};

export interface Llm {
  structured<T extends z.ZodType>(model: string, system: string, user: string, schema: T): Promise<z.infer<T>>;
}

/** Structured outputs reject some JSON Schema keywords, so remove them. */
function clean(node: unknown): unknown {
  if (Array.isArray(node)) return node.map(clean);
  if (typeof node !== "object" || node === null) return node;
  const skip = ["$schema", "minimum", "maximum", "minLength", "maxLength"];
  return Object.fromEntries(
    Object.entries(node).filter(([k]) => !skip.includes(k)).map(([k, v]) => [k, clean(v)]),
  );
}

export class Claude implements Llm {
  private client: Anthropic | undefined;
  totalCost = 0;

  async structured<T extends z.ZodType>(model: string, system: string, user: string, schema: T): Promise<z.infer<T>> {
    this.client ??= new Anthropic({ maxRetries: 3, timeout: 90_000 });
    const started = Date.now();
    const body = {
      model,
      max_tokens: 3000,
      system,
      messages: [{ role: "user" as const, content: user }],
      output_config: { format: { type: "json_schema", schema: clean(z.toJSONSchema(schema)) } },
    };
    const response = await this.client.messages.create(
      body as unknown as Anthropic.MessageCreateParamsNonStreaming,
    );
    const [priceIn, priceOut] = PRICES[model] ?? [0, 0];
    const cost = (response.usage.input_tokens * priceIn + response.usage.output_tokens * priceOut) / 1e6;
    this.totalCost += cost;
    mkdirSync("data", { recursive: true });
    appendFileSync("data/usage.jsonl", JSON.stringify({ model, cost, latencyMs: Date.now() - started }) + "\n");
    if (response.stop_reason === "max_tokens" || response.stop_reason === "refusal") {
      throw new Error(`Claude stopped early: ${response.stop_reason}`);
    }
    const text = response.content.map((b) => (b.type === "text" ? b.text : "")).join("");
    return schema.parse(JSON.parse(text));
  }
}
