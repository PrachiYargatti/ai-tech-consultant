import { z } from "zod";

export const CATEGORIES = [
  "how_to", "troubleshooting", "project_request", "refund_cancellation",
  "complaint", "quote_request", "follow_up", "account_security", "other",
] as const;
export const TOPICS = [
  "payments", "design", "members", "domain", "email", "search", "billing", "other",
] as const;

export const Classification = z.object({
  category: z.enum(CATEGORIES),
  topic: z.enum(TOPICS),
  urgency: z.enum(["low", "normal", "high"]),
  risk: z.enum(["low", "medium", "high"]),
  summary: z.string(),
  productQuestion: z.string(),
});
export type Classification = z.infer<typeof Classification>;

export const Draft = z.object({
  subject: z.string(),
  reply: z.string(),
  nextAction: z.string(),
  followUpInDays: z.number(),
});
export type Draft = z.infer<typeof Draft>;

export const KbAnswer = z.object({
  status: z.enum(["answered", "insufficient_evidence", "unavailable"]),
  answer: z.string(),
  sources: z.array(z.object({ title: z.string(), url: z.string() })),
  escalation_id: z.number().nullable().optional(),
});
export type KbAnswer = z.infer<typeof KbAnswer>;

export const NewEmail = z.object({
  from: z.string().min(3),
  subject: z.string().min(1),
  body: z.string().min(1).max(20_000),
});
export type Email = z.infer<typeof NewEmail> & { id: string; receivedAt: string };

export type Status = "new" | "pending" | "sent" | "auto_sent" | "rejected" | "needs_expert";

export interface Ticket {
  email: Email;
  status: Status;
  classification?: Classification;
  evidence?: KbAnswer;
  draft?: Draft;
  warnings: string[];
  promptVersion?: number;
  finalReply?: string;
  correctionReason?: string;
  followUpDue?: string;
  history: { at: string; action: string }[];
}

export interface PromptVersion {
  version: number;
  rules: string[];
  note: string;
  createdAt: string;
}

export interface KindStats {
  streak: number;
  total: number;
  unchanged: number;
  eligibleSinceRevoke: number;
}

export interface State {
  tickets: Record<string, Ticket>;
  kinds: Record<string, KindStats>;
  prompts: PromptVersion[];
  activePrompt: number;
}
