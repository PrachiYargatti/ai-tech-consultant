"""SQLite storage with hybrid search (keywords plus vectors)."""
import logging
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from . import config

log = logging.getLogger("kb.store")

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages(
  url TEXT PRIMARY KEY, title TEXT, lastmod TEXT, hash TEXT,
  status TEXT NOT NULL, attempts INTEGER DEFAULT 0, error TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY, url TEXT, title TEXT, text TEXT, image_url TEXT, embedding BLOB);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(title, text);
CREATE TABLE IF NOT EXISTS images(url TEXT PRIMARY KEY, description TEXT);
CREATE TABLE IF NOT EXISTS escalations(
  id INTEGER PRIMARY KEY, question TEXT, reason TEXT, status TEXT DEFAULT 'open',
  answer TEXT, created_at TEXT, resolved_at TEXT);
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, started_at TEXT, finished_at TEXT,
  added INTEGER, updated INTEGER, removed INTEGER, failed INTEGER, unchanged INTEGER);
"""
STOPWORDS = set("a an and are can do does for from how i in is it my of on or the to what "
                "where why with you your me we our be have has this that".split())


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Embedder:
    """Local embeddings. If the model cannot load, search falls back to keywords only."""

    def __init__(self) -> None:
        self._model: Any = None
        self._failed = config.EMBEDDINGS != "on"

    def encode(self, texts: list[str]) -> list[np.ndarray] | None:
        if self._failed or not texts:
            return None
        try:
            if self._model is None:
                from fastembed import TextEmbedding
                self._model = TextEmbedding("BAAI/bge-small-en-v1.5")
            return [np.asarray(v, dtype=np.float32) for v in self._model.embed(texts)]
        except Exception as error:  # download or runtime failure
            log.warning("Embeddings unavailable, using keyword search only: %s", error)
            self._failed = True
            return None


class Store:
    def __init__(self, path: Path | None = None, embedder: Embedder | None = None) -> None:
        self.path = path or config.DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.embedder = embedder or Embedder()
        with closing(self._connect()) as db:
            db.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def query(self, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return [dict(row) for row in db.execute(sql, args)]

    def execute(self, sql: str, args: tuple = ()) -> int:
        with closing(self._connect()) as db, db:
            return db.execute(sql, args).lastrowid or 0

    def replace_chunks(self, url: str, title: str, chunks: list[tuple[str, str | None]]) -> None:
        """Swap all chunks of one page in a single transaction (safe to repeat)."""
        vectors = self.embedder.encode([f"{title}\n{text}" for text, _ in chunks])
        with closing(self._connect()) as db, db:
            self._delete_chunks(db, url)
            for index, (text, image_url) in enumerate(chunks):
                blob = vectors[index].tobytes() if vectors else None
                row_id = db.execute(
                    "INSERT INTO chunks(url,title,text,image_url,embedding) VALUES(?,?,?,?,?)",
                    (url, title, text, image_url, blob)).lastrowid
                db.execute("INSERT INTO chunks_fts(rowid,title,text) VALUES(?,?,?)",
                           (row_id, title, text))

    @staticmethod
    def _delete_chunks(db: sqlite3.Connection, url: str) -> None:
        db.execute("DELETE FROM chunks_fts WHERE rowid IN (SELECT id FROM chunks WHERE url=?)", (url,))
        db.execute("DELETE FROM chunks WHERE url=?", (url,))

    def remove_page(self, url: str) -> None:
        with closing(self._connect()) as db, db:
            self._delete_chunks(db, url)
            db.execute("DELETE FROM pages WHERE url=?", (url,))

    def search(self, question: str, limit: int = 6) -> list[dict[str, Any]]:
        """Reciprocal rank fusion of keyword and vector results."""
        scores: dict[int, float] = {}
        words = [w for w in re.findall(r"[a-z0-9]+", question.lower()) if w not in STOPWORDS]
        if words:
            match = " OR ".join(f'"{w}"' for w in words)
            rows = self.query("SELECT rowid AS id FROM chunks_fts WHERE chunks_fts MATCH ? "
                              "ORDER BY bm25(chunks_fts, 3.0, 1.0) LIMIT 25", (match,))
            for rank, row in enumerate(rows):
                scores[row["id"]] = scores.get(row["id"], 0) + 1 / (60 + rank)
        vector = self.embedder.encode([question])
        if vector:
            rows = self.query("SELECT id, embedding FROM chunks WHERE embedding IS NOT NULL")
            if rows:
                matrix = np.stack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])
                norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(vector[0])
                similarity = matrix @ vector[0] / np.maximum(norms, 1e-9)
                for rank, index in enumerate(np.argsort(-similarity)[:25]):
                    row_id = rows[int(index)]["id"]
                    scores[row_id] = scores.get(row_id, 0) + 1 / (60 + rank)
        best = sorted(scores, key=lambda i: -scores[i])[:limit]
        if not best:
            return []
        marks = ",".join("?" * len(best))
        found = {r["id"]: r for r in self.query(
            f"SELECT id,url,title,text,image_url FROM chunks WHERE id IN ({marks})", tuple(best))}
        return [found[i] for i in best if i in found]
