"""Short news / policy teasers get the full article before scoring."""

from __future__ import annotations

import asyncio

from conftest import FakeToolBox, make_item

from edwatch.pipeline import enrich_thin
from edwatch.sources.fetchers import article_text

ARTICLE = "The province will require schools to publish rules for AI tutors used by students in grades 6 to 12. " * 6


class PageToolBox(FakeToolBox):
    async def call(self, name, args):
        self.calls.append((name, args))
        return {"ok": True, "text": ARTICLE}


def test_short_policy_teaser_is_enriched_but_long_paper_abstract_is_not():
    teaser = make_item(title="Ontario AI rules", url="https://k12dive.com/news/a", source="rss",
                       text="Ontario announced new AI guidance for schools on Monday.")       # ~60 chars
    paper = make_item(url="https://arxiv.org/abs/2612.1", text="x" * 300)                   # arXiv, 300 chars
    gnews = make_item(url="https://news.google.com/rss/articles/abc", source="rss", text="short")
    tb = PageToolBox()
    n = asyncio.run(enrich_thin(tb, [teaser, paper, gnews]))
    assert n == 1 and [a["url"] for _, a in tb.calls] == ["https://k12dive.com/news/a"]
    assert teaser.text.startswith("Ontario announced") and "grades 6 to 12" in teaser.text


def test_article_text_prefers_paragraphs_over_menus():
    page = ("<html><nav>Home News Policy Subscribe Login</nav><p>Menu</p>"
            f"<article><p>{ARTICLE}</p><p>Short.</p></article><footer>© 2026</footer></html>")
    text = article_text(page)
    assert text.startswith("The province") and "Subscribe" not in text and "©" not in text
