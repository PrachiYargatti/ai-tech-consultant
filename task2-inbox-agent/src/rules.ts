// Safety and autonomy rules. Plain code, no model, so they can be tested.
import type { Classification, KbAnswer, KindStats, Ticket } from "./types.ts";

export const STREAK_NEEDED = 20;
export const AUDIT_EVERY = 5;
const NEVER_AUTO = new Set([
  "refund_cancellation", "complaint", "quote_request", "project_request", "account_security", "other",
]);

/** "The same kind" means same category and same topic. */
export const kindOf = (c: Classification): string => `${c.category}/${c.topic}`;

/** "Without changing" means identical text once spacing differences are ignored. */
export const unchanged = (draft: string, sent: string): boolean =>
  draft.replace(/\s+/g, " ").trim() === sent.replace(/\s+/g, " ").trim();

/** Phrases that promise money, dates or work. A human must confirm them. */
export function guardrails(reply: string, evidence: KbAnswer): string[] {
  const checks: [RegExp, string][] = [
    [/\b(we|i)('ll| will| have| can)\b[^.]{0,40}\brefund/i, "Promises a refund"],
    [/\bguarantee/i, "Uses a guarantee"],
    [/(₹|\$|\bINR\b|\bUSD\b)\s?\d/i, "States a price"],
    [/\b(by|before) (tomorrow|today|monday|tuesday|wednesday|thursday|friday)\b/i, "Promises a date"],
  ];
  const found = checks.filter(([pattern]) => pattern.test(reply)).map(([, label]) => label);
  const allowed = new Set(evidence.sources.map((s) => s.url));
  for (const url of reply.match(/https?:\/\/[^\s)>\]]+/g) ?? []) {
    if (!allowed.has(url.replace(/[.,]$/, ""))) found.push(`Unverified link: ${url}`);
  }
  return found;
}

export const emptyStats = (): KindStats => ({ streak: 0, total: 0, unchanged: 0, eligibleSinceRevoke: 0 });

export function recordReview(stats: KindStats, wasUnchanged: boolean): KindStats {
  return {
    total: stats.total + 1,
    unchanged: stats.unchanged + (wasUnchanged ? 1 : 0),
    streak: wasUnchanged ? stats.streak + 1 : 0,
    eligibleSinceRevoke: wasUnchanged ? stats.eligibleSinceRevoke : 0,
  };
}

export function canAutoSend(ticket: Ticket, stats: KindStats, enabled: boolean): boolean {
  const c = ticket.classification;
  return Boolean(
    enabled && c && stats.streak >= STREAK_NEEDED &&
    !NEVER_AUTO.has(c.category) && c.risk === "low" && c.urgency !== "high" &&
    ticket.evidence?.status === "answered" && ticket.warnings.length === 0 &&
    // Every 5th eligible email still goes to a human, so quality stays measured.
    (stats.eligibleSinceRevoke + 1) % AUDIT_EVERY !== 0,
  );
}
