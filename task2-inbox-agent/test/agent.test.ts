import assert from "node:assert/strict";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { Agent } from "../src/agent.ts";
import type { Llm } from "../src/llm.ts";
import { guardrails } from "../src/rules.ts";
import { Store } from "../src/store.ts";
import type { KbAnswer } from "../src/types.ts";

const evidence: KbAnswer = { status: "answered", answer: "Use Settings.", sources: [{ title: "A", url: "https://a.test/1" }] };

const fake = (category: string): Llm => ({
  structured: async (_m, system, _u, schema) =>
    schema.parse(system.startsWith("Classify")
      ? { category, topic: "design", urgency: "normal", risk: "low", summary: "s", productQuestion: "q" }
      : { subject: "Re", reply: "Open Settings.", nextAction: "none", followUpInDays: 0 }),
});

function setup(category = "how_to") {
  const store = new Store(join(mkdtempSync(join(tmpdir(), "inbox-")), "s.json"));
  const agent = new Agent(store, fake(category), async () => evidence);
  let n = 0;
  const next = async () => {
    const id = `T${++n}`;
    store.state.tickets[id] = { email: { id, from: "a@b.test", subject: "s", body: "b", receivedAt: "" }, status: "new", warnings: [], history: [] };
    return agent.process(id);
  };
  return { agent, next, store };
}

test("auto-send starts only after 20 unchanged sends, then loses it on an edit", async () => {
  process.env.AUTO_SEND = "on";
  const { agent, next } = setup();
  for (let i = 0; i < 20; i++) {
    const t = await next();
    assert.equal(t.status, "pending");
    agent.send(t.email.id, "Open   Settings.");
  }
  const auto = await next();
  assert.equal(auto.status, "auto_sent");
  agent.revoke(auto.email.id, "wrong");
  assert.equal((await next()).status, "pending");
});

test("refunds are never sent automatically", async () => {
  process.env.AUTO_SEND = "on";
  const { agent, next } = setup("refund_cancellation");
  for (let i = 0; i < 21; i++) {
    const t = await next();
    assert.equal(t.status, "pending");
    agent.send(t.email.id, t.draft!.reply);
  }
});

test("the same email cannot be sent twice", async () => {
  const { agent, next } = setup();
  const t = await next();
  agent.send(t.email.id, "x");
  assert.throws(() => agent.send(t.email.id, "x"));
});

test("risky promises and unknown links are flagged", () => {
  const found = guardrails("We will refund you $50 by Friday. See https://evil.test/x", evidence);
  assert.equal(found.length, 4);
  assert.deepEqual(guardrails("See https://a.test/1.", evidence), []);
});
