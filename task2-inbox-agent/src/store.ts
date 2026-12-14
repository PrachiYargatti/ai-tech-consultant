// A small JSON file store. Writes go to a temp file first, so a crash cannot corrupt it.
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import type { PromptVersion, State } from "./types.ts";

const FIRST_PROMPT: PromptVersion = {
  version: 1,
  rules: ["Greet the customer by name if known.", "Keep it under 150 words.", "Sign off as 'Support Team'."],
  note: "Starting rules",
  createdAt: new Date().toISOString(),
};

export class Store {
  state: State;
  private path: string;

  constructor(path: string) {
    this.path = path;
    this.state = existsSync(path)
      ? (JSON.parse(readFileSync(path, "utf8")) as State)
      : { tickets: {}, kinds: {}, prompts: [FIRST_PROMPT], activePrompt: 1 };
  }

  save(): void {
    mkdirSync(dirname(this.path), { recursive: true });
    writeFileSync(`${this.path}.tmp`, JSON.stringify(this.state, null, 1));
    renameSync(`${this.path}.tmp`, this.path);
  }
}
