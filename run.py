"""Start all three apps with one command:  python run.py"""
import importlib.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEEDED = ["fastapi", "uvicorn", "httpx", "bs4", "numpy", "pydantic", "anthropic", "streamlit", "fastembed"]


def key_configured() -> bool:
    if os.getenv("ANTHROPIC_API_KEY"):
        return True
    env = ROOT / ".env"
    return env.exists() and any(
        line.startswith("ANTHROPIC_API_KEY=") and line.strip() != "ANTHROPIC_API_KEY="
        for line in env.read_text().splitlines())


def main() -> None:
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12 or newer is needed.")
    npm = shutil.which("npm")
    if not npm:
        sys.exit("Node.js 22 or newer is needed (npm was not found).")
    if not key_configured():
        sys.exit("Copy .env.example to .env and add your ANTHROPIC_API_KEY first.")
    if any(importlib.util.find_spec(name) is None for name in NEEDED):
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")])
    inbox = ROOT / "task2-inbox-agent"
    if not (inbox / "node_modules").exists():
        subprocess.check_call([npm, "install"], cwd=inbox)

    python = sys.executable
    services = [
        ([python, "-m", "uvicorn", "kb.api:app", "--port", "8000"], ROOT / "task1-knowledge-brain"),
        ([npm, "start"], inbox),
        ([python, "-m", "streamlit", "run", "app.py", "--server.port", "8501",
          "--server.address", "127.0.0.1", "--server.headless", "true", "--browser.gatherUsageStats", "false"],
         ROOT / "task3-meeting-to-scope"),
    ]
    processes = [subprocess.Popen(command, cwd=folder) for command, folder in services]
    print("\nKnowledge Brain  http://127.0.0.1:8000   (API docs at /docs)"
          "\nInbox Agent      http://127.0.0.1:3000"
          "\nScope Builder    http://127.0.0.1:8501\nPress Ctrl+C to stop.\n")
    try:
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        print("A service stopped. Shutting down the others.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            process.terminate()


if __name__ == "__main__":
    main()
