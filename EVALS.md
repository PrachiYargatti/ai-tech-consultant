# Evaluations

**No model results yet.** Run the commands below with your API key and fill in the tables. Do not guess.

## Method

| Task | Cases | What counts as a pass | Command |
|---|---|---|---|
| Knowledge | 24 (6 should be refused) | Answers or refuses correctly; cites the expected article where one is set | `python -m evals.run` |
| Inbox | 50 emails | Category and urgency match; drafts graded by hand | `npm run eval` |
| Scope | 22 | Expected requirements or changes found | `python -m evals.run` |

Before the run: add the correct article ID to `expect_source` for each Knowledge case. Read every Knowledge
answer and mark it correct or not. An automatic pass does not prove the text is right.

Grade each email draft 1 (unusable), 2 (needs edits) or 3 (send as is).

## Results

| Task | Model | Passed | Quality (hand graded) | Median time | Cost per item |
|---|---|---|---|---|---|
| Knowledge | Haiku 5.5 | pending | pending | pending | pending |
| Knowledge | Sonnet 5.5 | pending | pending | pending | pending |
| Inbox | Haiku 5.5 | pending | pending | pending | pending |
| Inbox | Sonnet 5.5 | pending | pending | pending | pending |
| Scope | Haiku 5.5 | pending | pending | pending | pending |
| Scope | Sonnet 5.5 | pending | pending | pending | pending |

Cost uses the list prices in `llm.py` / `llm.ts`; confirm them on the pricing page. Multiply by your
exchange rate to report rupees.

## Learning check
Run the inbox eval with rules v1. Review 10 to 15 drafts, propose new rules, activate them, and grade the
same held-out emails again with
`npm run eval -- --test-only` (it uses whichever rules version is active). Report the edit rate before and after.

## Reliability and safety (covered by offline tests)
| Check | Where |
|---|---|
| Failed page is retried; broken sitemap deletes nothing | Task 1 tests |
| Uncited answer is refused and escalated once | Task 1 tests |
| 20-in-a-row rule, revocation, no auto refunds, no double send | Task 2 tests |
| Unapproved proposal cannot be produced; unverified quote is marked unclear | Task 3 tests |

## Failures found and fixes
Record real ones: the input, what happened, the change, and the result after the change.

| Input | What went wrong | Change | After |
|---|---|---|---|
| | | | |
