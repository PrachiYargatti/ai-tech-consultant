// The only way this task gets product knowledge: the Task 1 HTTP API.
import { KbAnswer } from "./types.ts";

export async function askKnowledgeBrain(question: string): Promise<KbAnswer> {
  const url = `${process.env.KB_URL ?? "http://127.0.0.1:8000"}/query`;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: { "content-type": "application/json", "x-api-key": process.env.KB_API_KEY ?? "" },
        body: JSON.stringify({ question }),
        signal: AbortSignal.timeout(60_000),
      });
      if (response.ok) return KbAnswer.parse(await response.json());
      if (response.status < 500) break;
    } catch {
      // network error or timeout: try again
    }
    await new Promise((resolve) => setTimeout(resolve, 500 * 2 ** attempt));
  }
  return { status: "unavailable", answer: "", sources: [] };
}
