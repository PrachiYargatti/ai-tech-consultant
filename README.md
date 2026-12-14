# AI Tech Consultant

Answers product questions, drafts customer email replies, and turns client meetings into a scope of work.
A human approves anything that reaches a client.

## Needs
Python 3.12+, Node.js 22+, an Anthropic API key.

## Run
```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
cp .env.example .env                                  # add your ANTHROPIC_API_KEY
pip install -r requirements.txt
(cd task1-knowledge-brain && python -m kb.crawler --limit 20)   # first time only; drop --limit for all
cd ..
python run.py                                         # one command starts everything
```

| App | Address |
|---|---|
| Knowledge chat and expert queue | http://127.0.0.1:8000 (API docs: `/docs`) |
| Inbox review | http://127.0.0.1:3000 |
| Scope builder | http://127.0.0.1:8501 |

The crawl waits between requests and can be stopped and restarted. Set `DAILY_CRAWL=on` to refresh daily,
or run `python -m kb.crawler` from a scheduler.

## Test (no API key needed)
```bash
(cd task1-knowledge-brain && python -m pytest tests)
(cd task2-inbox-agent && npm install && npm run typecheck && npm test)
(cd task3-meeting-to-scope && python -m pytest tests)
```

## Evaluate (uses your API key)
```bash
(cd task1-knowledge-brain && python -m evals.run)
(cd task2-inbox-agent && npm run eval)        # Knowledge Brain must be running
(cd task3-meeting-to-scope && python -m evals.run)
```

Email sending is simulated. Sample emails and transcripts were written by AI and should be replaced.
