"""Offline tests: the help center and Claude are replaced with fakes."""
import asyncio

import httpx
import pytest

from kb.answer import Draft, answer_question, resolve
from kb.crawler import Crawler, ImageNote
from kb.llm import strict_schema
from kb.parser import parse_article, parse_sitemap
from kb.store import Embedder, Store

BASE = "https://help.example.test"


def page(title: str, body: str) -> str:
    return f'<html><h1>{title}</h1><nav>menu</nav><div class="article-body"><p>{body}</p></div></html>'


class Site:
    def __init__(self) -> None:
        self.pages = {f"{BASE}/articles/{n}": page(f"Guide {n}", f"Topic{n} setting lives in admin.")
                      for n in range(1, 5)}
        self.broken: set[str] = set()
        self.lastmod = "2026-01-01"

    def handle(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        if url.endswith("sitemap.xml"):
            items = "".join(f"<url><loc>{u}</loc><lastmod>{self.lastmod}</lastmod></url>"
                            for u in self.pages)
            return httpx.Response(200, text=f'<urlset xmlns="x">{items}</urlset>')
        if url in self.broken:
            return httpx.Response(503)
        return httpx.Response(200, text=self.pages[url])


class FakeLLM:
    def __init__(self, draft: Draft | None = None) -> None:
        self.draft = draft

    async def structured(self, model, system, content, schema, max_tokens=4000):
        return self.draft if schema is Draft else ImageNote(description="a button")


@pytest.fixture
def store(tmp_path):
    embedder = Embedder()
    embedder._failed = True
    return Store(tmp_path / "kb.sqlite", embedder)


def crawl(store: Store, site: Site) -> dict[str, int]:
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(site.handle)) as client:
            return await Crawler(store, FakeLLM(), client, delay=0).run(f"{BASE}/sitemap.xml")
    return asyncio.run(go())


def test_incremental_crawl_resume_and_removal(store):
    site = Site()
    site.broken.add(f"{BASE}/articles/2")
    assert crawl(store, site) == {"added": 3, "updated": 0, "removed": 0, "failed": 1, "unchanged": 0}
    site.broken.clear()
    assert crawl(store, site)["added"] == 0  # the failed page is retried
    assert len(store.query("SELECT * FROM pages WHERE status='done'")) == 4
    del site.pages[f"{BASE}/articles/1"]
    assert crawl(store, site)["removed"] == 1
    assert all("Guide 1" != h["title"] for h in store.search("Topic1 setting"))


def test_broken_sitemap_removes_nothing(store):
    site = Site()
    crawl(store, site)
    site.pages = {f"{BASE}/articles/1": page("Guide 1", "text")}
    assert crawl(store, site)["removed"] == 0


def test_uncited_answer_is_escalated_once_then_learned(store):
    crawl(store, Site())
    llm = FakeLLM(Draft(answered=True, answer="made up", reason="", used_sources=[99]))
    first = asyncio.run(answer_question(store, llm, "Where is Topic3?"))
    second = asyncio.run(answer_question(store, llm, "Where is Topic3?"))
    assert first.status == "insufficient_evidence"
    assert first.escalation_id == second.escalation_id
    assert resolve(store, first.escalation_id, "Under Zebra settings.")
    assert "Zebra" in store.search("Zebra settings")[0]["text"]


def test_parser_keeps_screenshot_context():
    html = '<h1>T</h1><article><p>Click advanced.</p><p><img src="/a.png"></p></article>'
    article = parse_article(html, f"{BASE}/articles/9")
    assert article.images[0].url == f"{BASE}/a.png"
    assert "Click advanced." in article.images[0].context


def test_sitemap_index_and_strict_schema():
    assert parse_sitemap("<sitemapindex><sitemap><loc>a</loc></sitemap></sitemapindex>") == (["a"], {})
    schema = strict_schema(Draft.model_json_schema())
    assert schema["additionalProperties"] is False and "title" not in schema
