"""Settings, read from the environment (and the .env file at the repo root)."""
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

DB_PATH = Path(os.getenv("KB_DB", str(ROOT / "data" / "kb.sqlite")))
SITEMAP_URL = os.getenv("SITEMAP_URL", "https://support.brilliantdirectories.com/support/sitemap.xml")
ANSWER_MODEL = os.getenv("KB_ANSWER_MODEL", "claude-sonnet-5-5")
VISION_MODEL = os.getenv("KB_VISION_MODEL", "claude-haiku-5-5")
CRAWL_DELAY = float(os.getenv("CRAWL_DELAY_SECONDS", "1.0"))
MAX_IMAGES = int(os.getenv("MAX_IMAGES_PER_ARTICLE", "6"))
EMBEDDINGS = os.getenv("EMBEDDINGS", "on")
DAILY_CRAWL = os.getenv("DAILY_CRAWL", "off") == "on"
API_KEY = os.getenv("KB_API_KEY", "")
USER_AGENT = "KnowledgeBrainBot/1.0 (student project; polite crawler)"
