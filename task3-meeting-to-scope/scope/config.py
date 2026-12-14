"""Settings, read from the environment and the .env file at the repo root."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env(path: Path = ROOT.parent / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()

DATA = Path(os.getenv("SCOPE_DATA", str(ROOT / "data")))
KB_URL = os.getenv("KB_URL", "http://127.0.0.1:8000")
KB_API_KEY = os.getenv("KB_API_KEY", "")
FAST_MODEL = os.getenv("SCOPE_FAST_MODEL", "claude-haiku-5-5")
MAIN_MODEL = os.getenv("SCOPE_MAIN_MODEL", "claude-sonnet-5-5")
HOURLY_RATE = float(os.getenv("HOURLY_RATE_INR", "1500"))
