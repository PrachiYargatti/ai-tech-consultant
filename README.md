# AI Tech Consultant

An assistant for a software or service business. It answers product questions from a help center, drafts
customer email replies, and turns client meetings into a scope of work. **A human approves replies and
proposals before they reach a client.** (Automatic email replies exist but are off by default.)

## The three parts

| Part | What it does | Built with | Address |
|---|---|---|---|
| **1. Knowledge Brain** | Answers from help articles with sources. Unknown questions go to an expert, whose answer is remembered. | Python, FastAPI, SQLite | http://127.0.0.1:8000 |
| **2. Inbox Agent** | Sorts emails and drafts replies to send, edit or reject. Learns from edits. | TypeScript, Node.js | http://127.0.0.1:3000 |
| **3. Scope Builder** | Turns transcripts into requirements, hour estimates and a proposal. Shows what changed after a follow-up. | Python, Streamlit | http://127.0.0.1:8501 |

```mermaid
flowchart LR
  H[Help center] --> K[1. Knowledge Brain]
  K -->|API| I[2. Inbox Agent]
  K -->|API| S[3. Scope Builder]
  I --> A[Human approval]
  S --> A
```

## Quick start

You need Python 3.12+, Node.js 22+ and a [Claude API key](https://platform.claude.com) (paid).

**1. Get the code**
```bash
git clone https://github.com/PrachiYargatti/ai-tech-consultant.git
cd ai-tech-consultant
```

**2. Set up Python**

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
copy .env.example .env
```

Mac or Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env
```

**3. Add your key** to `.env`:
```
ANTHROPIC_API_KEY=your-key
```

**4. Install, load some help articles, and start**
```bash
pip install -r requirements.txt
cd task1-knowledge-brain
python -m kb.crawler --limit 20
cd ..
python run.py
```

Remove `--limit 20` to load every article. Press `Ctrl+C` to stop.

## Tests (no API key needed)

Run each block from the project folder.

```bash
cd task1-knowledge-brain
python -m pytest tests
```
```bash
cd task2-inbox-agent
npm install
npm test
```
```bash
cd task3-meeting-to-scope
python -m pytest tests
```

## More information
- [DESIGN.md](DESIGN.md): how it works, choices made and known limits
- [EVALS.md](EVALS.md): how to compare models, and the results
- [AI_LOG.md](AI_LOG.md): how AI tools were used

## Current status
- Offline tests use stand-ins for Claude and the help center.
- Not yet verified with the real Claude API or real help articles. Model evaluations are pending.
- Email sending is simulated.
- The starting code, sample emails and sample transcripts were generated with AI.
