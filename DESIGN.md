# Design

> Draft. Rewrite it in your own words, and change anything you did not choose or test.

## 1. The problem
A small software company loses hours on work around the code. Staff hunt for answers in the help center,
answer the same emails, and turn vague meetings into quotes by hand. Each delay costs sales. Each wrong
promise costs money.

So the system has one rule: **say only what can be backed up, and let a human decide what leaves the company.**

## 2. How the three parts connect

```mermaid
flowchart LR
  HC[Help center sitemap] -->|polite daily crawl| KB[(Task 1: Knowledge Brain<br/>SQLite: text + vectors)]
  Expert[Human expert] -->|approved answers| KB
  KB -->|POST /query| IA[Task 2: Inbox Agent]
  KB -->|POST /query| SC[Task 3: Scope team]
  Email[Customer email] --> IA --> R1[Human review] --> Out[Customer]
  Meet[Meeting transcript] --> SC --> R2[Human approval] --> Out
  R1 -->|edits become examples and rule versions| IA
  R2 -->|review notes guide estimates| SC
```

Tasks 2 and 3 only use the HTTP API. They never read Task 1's database. Another business can swap the
help center and keep both apps.

## 3. Task 1: Knowledge Brain

**Crawl.** One request at a time with a delay, `robots.txt` respected, retries only for temporary errors.
Every page's status is saved, so a stopped crawl continues. A failed page does not stop the run.

**Freshness.** The sitemap's `lastmod` decides what to refetch. A content hash skips unchanged text.
Removed pages are deleted from search. If the sitemap suddenly loses more than half its pages, nothing is
deleted, because that is more likely a broken sitemap than real removals.

**Images.** Screenshots often hold the answer. Claude describes each one with the nearby text, and the
description is searchable and linked to its article. Descriptions are cached.

**Search.** Keyword search finds exact setting names. Vector search finds meaning. The two rankings are fused.

**Trust.** The answer must cite a retrieved source. No valid citation means "I don't know" and a task for
an expert. The expert's answer is stored as its own record and becomes searchable.

## 4. Task 2: Inbox Agent

Steps: classify, ask the Knowledge Brain, draft, check in code, human review.

**Guardrails in code.** Promised refunds, prices, dates, guarantees and unknown links are flagged.

**Learning.** Three things happen with human edits:
1. The last three edited replies of the same kind are shown to the drafter as examples.
2. Edits can be turned into a new version of the writing rules. A human activates it.
3. Any old version can be restored.

**When may it send alone?**
- "Same kind" = same category and same topic.
- "Without changing" = identical text, ignoring spacing.
- 20 in a row are needed. One edit, rejection or flagged mistake resets the count.
- Refunds, complaints, quotes, project requests and security are never automatic.
- Urgent, risky, unsupported or flagged replies are never automatic.
- Every 5th eligible email still goes to a human, so quality is still measured.
- It is off by default (`AUTO_SEND=off`).

## 5. Task 3: Meeting to Scope

| Agent | One job | Hands on |
|---|---|---|
| Analyst | Extract requirements with exact quotes | Requirements, questions |
| Comparer | Follow-ups: compare with the **approved** scope | Added, modified, removed |
| Feasibility | Ask the Knowledge Brain first | Setting, partial, custom or unclear |
| Estimator | Tasks with low, likely, high hours | Work items |
| Writer | Plain-English narrative | Proposal text |

The pipeline is fixed, so it is ordinary Python rather than an agent framework.

Code, not the model, does the parts that must be exact: totals and prices, ID matching, checking that each
quote exists in the transcript, blocking "the product already does this" without a source, and locking the
client copy until approval. Long transcripts are split on lines with overlap, extracted in parts, then merged.

## 6. Model choices (to be confirmed by evals)

| Job | Starting model | Reason to test |
|---|---|---|
| Describe screenshots | Haiku 5.5 | High volume |
| Answer questions | Sonnet 5.5 | Wrong answers reach customers |
| Classify email | Haiku 5.5 | Short, repeated task |
| Draft reply | Sonnet 5.5 | Tone and care matter |
| Extract from transcripts | Haiku 5.5 | Done per chunk |
| Compare, estimate, write | Sonnet 5.5 | Needs judgment |

These are starting guesses. Replace this table's reasons with numbers from `EVALS.md`.

## 7. Why these tools
- **SQLite** with FTS5: one file, no server, enough for hundreds of articles.
- **Local embeddings** (bge-small): no extra API key or per-call cost.
- **Plain Node server and Streamlit:** simple screens with little code to explain.

## 8. Dropped on purpose
| Feature | Why |
|---|---|
| Real email integration | Sending is simulated; the review flow is what matters |
| Audio transcription | Transcripts are pasted or uploaded |
| User accounts | All apps listen on this computer only |
| Vector database, agent framework | Not needed at this size |
| Model fine-tuning | Examples and versioned rules can be undone |

## 9. What breaks
- A large redesign of the help center could defeat the page parser.
- Vector search compares every chunk, which gets slow at very large sizes.
- Image descriptions can be wrong.
- A follow-up can be matched to the wrong requirement. The reviewer must check the change tab.
- The comparer reads a follow-up transcript in one call; very long follow-ups are not split.
- The guardrails are word patterns and will miss some promises.
- The inbox uses a single JSON file, fit for one reviewer.
- The Knowledge Brain checks that a source exists, not that it supports every sentence.

## 10. Next
Claim-by-claim citation checking, real mail integration, per-user accounts, and tracking estimates against
actual hours.
