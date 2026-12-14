import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage } from "node:http";
import { z } from "zod";
import { Agent } from "./agent.ts";
import { Claude } from "./llm.ts";
import { Store } from "./store.ts";
import { NewEmail, type Email, type Ticket } from "./types.ts";

try { process.loadEnvFile("../.env"); } catch { /* no .env file */ }

const store = new Store(process.env.INBOX_DB ?? "data/state.json");
const agent = new Agent(store, new Claude());

function addEmail(email: Email): Ticket {
  return (store.state.tickets[email.id] ??= { email, status: "new", warnings: [], history: [] });
}

if (!Object.keys(store.state.tickets).length) {
  const samples = JSON.parse(readFileSync("data/emails.json", "utf8")) as Omit<Email, "receivedAt">[];
  for (const { id, from, subject, body } of samples) {
    addEmail({ id, from, subject, body, receivedAt: new Date().toISOString() });
  }
  store.save();
}

async function readJson(request: IncomingMessage): Promise<unknown> {
  // Requiring JSON blocks cross-site form posts.
  if (!request.headers["content-type"]?.startsWith("application/json")) throw new Error("Send JSON");
  let text = "";
  for await (const chunk of request) {
    text += chunk;
    if (text.length > 100_000) throw new Error("Request too large");
  }
  return JSON.parse(text || "{}");
}

const Action = z.object({
  reply: z.string().default(""),
  reason: z.string().default(""),
  needsExpert: z.boolean().default(false),
  version: z.number().default(0),
});

async function route(request: IncomingMessage): Promise<unknown> {
  const parts = new URL(request.url ?? "/", "http://x").pathname.split("/").filter(Boolean);
  if (request.method === "GET" && parts[1] === "state") return store.state;
  if (request.method !== "POST") throw new Error("Not found");
  const body = await readJson(request);
  const [, resource, id, action] = parts;
  if (resource === "emails" && !id) {
    const ticket = addEmail({ ...NewEmail.parse(body), id: `E${Date.now()}`, receivedAt: new Date().toISOString() });
    store.save();
    return ticket;
  }
  const data = Action.parse(body);
  if (resource === "emails" && id) {
    if (action === "process") return agent.process(id);
    if (action === "send" && data.reply.trim()) return agent.send(id, data.reply, data.reason);
    if (action === "reject") return agent.reject(id, data.reason, data.needsExpert);
    if (action === "revoke") return agent.revoke(id, data.reason);
  }
  if (resource === "rules" && id === "propose") return agent.proposeRules();
  if (resource === "rules" && id === "activate") {
    agent.activate(data.version);
    return { ok: true };
  }
  throw new Error("Not found");
}

const port = Number(process.env.INBOX_PORT ?? 3000);
createServer(async (request, response) => {
  if (!request.url?.startsWith("/api/")) {
    response.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    response.end(readFileSync("public/index.html"));
    return;
  }
  try {
    const result = await route(request);
    response.writeHead(200, { "content-type": "application/json" });
    response.end(JSON.stringify(result));
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    console.error(message);
    response.writeHead(400, { "content-type": "application/json" });
    response.end(JSON.stringify({ error: message }));
  }
}).listen(port, "127.0.0.1", () => console.log(`Inbox Agent on http://127.0.0.1:${port}`));
