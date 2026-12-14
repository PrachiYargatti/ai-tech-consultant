// Compare models on the 50 emails:  npm run eval
// Needs the Knowledge Brain running. Drafts are saved for a human to grade.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { Agent } from "./agent.ts";
import { Claude } from "./llm.ts";
import { Store } from "./store.ts";

try { process.loadEnvFile("../.env"); } catch { /* no .env file */ }
process.env.AUTO_SEND = "off";

interface Case { id: string; from: string; subject: string; body: string; category: string; urgent: boolean }
const all = JSON.parse(readFileSync("data/emails.json", "utf8")) as Case[];
const cases = process.argv.includes("--test-only") ? all.slice(35) : all;
const modelList = ["claude-haiku-5-5", "claude-sonnet-5-5"];
const rows: string[] = ["model,id,expected,got,category_ok,urgency_ok,latency_ms,cost_usd,warnings,draft,error"];
const csv = (v: unknown) => `"${String(v).replaceAll('"', '""')}"`;

for (const model of modelList) {
  process.env.INBOX_CLASSIFY_MODEL = model;
  process.env.INBOX_DRAFT_MODEL = model;
  const store = new Store(`data/eval-${model}-${Date.now()}.json`);
  // Use the writing rules that are active in the app, so before/after can be compared.
  if (existsSync("data/state.json")) {
    const live = new Store("data/state.json").state;
    store.state.prompts = live.prompts;
    store.state.activePrompt = live.activePrompt;
  }
  const llm = new Claude();
  const agent = new Agent(store, llm);
  let correct = 0;
  for (const c of cases) {
    store.state.tickets[c.id] = {
      email: { id: c.id, from: c.from, subject: c.subject, body: c.body, receivedAt: new Date().toISOString() },
      status: "new", warnings: [], history: [],
    };
    const before = llm.totalCost;
    const started = Date.now();
    try {
      const t = await agent.process(c.id);
      const got = t.classification!.category;
      const ok = got === c.category;
      if (ok) correct++;
      rows.push([model, c.id, c.category, got, ok, (t.classification!.urgency === "high") === c.urgent,
        Date.now() - started, (llm.totalCost - before).toFixed(6), csv(t.warnings.join("; ")), csv(t.draft!.reply), ""].join(","));
      console.log(model, c.id, ok ? "ok" : `WRONG (${got})`);
    } catch (error) {
      rows.push([model, c.id, c.category, "", false, false, Date.now() - started, 0, "", "", csv(error)].join(","));
      console.log(model, c.id, "ERROR", String(error));
    }
  }
  console.log(`\n${model} (rules v${store.state.activePrompt}): category ${correct}/${cases.length}, cost per email $${(llm.totalCost / cases.length).toFixed(5)}\n`);
}
writeFileSync("data/eval-results.csv", rows.join("\n"));
console.log("Saved data/eval-results.csv. Grade the drafts by hand before reporting quality.");
