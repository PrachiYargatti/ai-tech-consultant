"""Turn a help-center page into clean text sections and a list of screenshots."""
import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag


@dataclass
class Image:
    url: str
    context: str


@dataclass
class Article:
    title: str
    sections: list[str] = field(default_factory=list)
    images: list[Image] = field(default_factory=list)

    @property
    def hash(self) -> str:
        data = "|".join([self.title, *self.sections, *(i.url for i in self.images)])
        return hashlib.sha256(data.encode()).hexdigest()


def parse_sitemap(xml: str) -> tuple[list[str], dict[str, str]]:
    """Return (child sitemaps, {page url: lastmod})."""
    root = ET.fromstring(xml.encode())
    children: list[str] = []
    pages: dict[str, str] = {}
    for node in root:
        values = {c.tag.split("}")[-1]: (c.text or "").strip() for c in node}
        loc = values.get("loc", "")
        if not loc:
            continue
        if node.tag.endswith("sitemap"):
            children.append(loc)
        else:
            pages[loc] = values.get("lastmod", "")
    return children, pages


def parse_article(html: str, url: str, max_chars: int = 1800) -> Article:
    soup = BeautifulSoup(html, "html.parser")
    heading = (soup.select_one(".article-title") or soup.select_one("h2.heading")
               or soup.select_one("h1") or soup.title)
    title = heading.get_text(" ", strip=True) if heading else url
    body = None
    for selector in (".article-body", "#article-body", "[itemprop=articleBody]", "article", "main"):
        body = soup.select_one(selector)
        if body:
            break
    if body is None:
        return Article(title=title)
    for junk in body.select("script, style, nav, footer, form, .article-vote"):
        junk.decompose()

    images: list[Image] = []
    for img in body.find_all("img"):
        src = img.get("data-src") or img.get("src") or ""
        width = str(img.get("width", ""))
        if not src or src.startswith("data:") or (width.isdigit() and int(width) < 80):
            continue
        parent = img.find_parent(["p", "li", "div"])
        previous = parent.find_previous(["p", "li", "h2", "h3"]) if isinstance(parent, Tag) else None
        context = " ".join(n.get_text(" ", strip=True) for n in (previous, parent) if n is not None)
        images.append(Image(url=urljoin(url, str(src)), context=(context or title)[:500]))

    sections: list[str] = []
    current = ""
    for line in body.get_text("\n", strip=True).split("\n"):
        heading_break = len(current) > max_chars // 2 and len(line) < 80 and not line.endswith(".")
        if current and (len(current) + len(line) > max_chars or heading_break):
            sections.append(current)
            current = current.split("\n")[-1][-200:]  # small overlap
        current = f"{current}\n{line}" if current else line
    if current:
        sections.append(current)
    return Article(title=title, sections=sections, images=images)
