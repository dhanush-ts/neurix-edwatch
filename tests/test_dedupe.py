from conftest import make_item

from edwatch.dedupe import canonical_url, is_near_duplicate, title_key
from edwatch.pipeline import dedupe_batch, drop_seen
from edwatch.store import Store


def test_canonical_url_strips_tracking_and_normalises():
    a = canonical_url("http://www.EdSurge.com/news/2026-ai-tutors/?utm_source=rss&utm_medium=feed#top")
    b = canonical_url("https://edsurge.com/news/2026-ai-tutors")
    assert a == b


def test_arxiv_versions_collapse():
    assert canonical_url("https://arxiv.org/abs/2612.01234v1") == canonical_url("http://arxiv.org/pdf/2612.01234v3")


def test_google_news_publisher_suffix_ignored():
    assert title_key("Ontario issues AI guidance for schools - CBC News") == title_key("Ontario issues AI guidance for schools")


def test_near_duplicate_titles():
    assert is_near_duplicate("OpenAI launches study mode for students in ChatGPT",
                             ["OpenAI launches ChatGPT study mode for students"])
    assert not is_near_duplicate("Knowledge tracing with transformers", ["Ontario AI policy for schools"])


def test_batch_dedupe_prefers_arxiv_copy():
    hn = make_item(source="hackernews", url="https://arxiv.org/abs/2612.01234", text="")
    ax = make_item(source="arxiv", url="https://arxiv.org/abs/2612.01234v2")
    other = make_item(title="Ontario publishes AI guidance for K-12 classrooms", url="https://ontario.ca/x", source="rss")
    kept, removed = dedupe_batch([hn, ax, other])
    assert removed == 1
    assert {i.source for i in kept} == {"arxiv", "rss"}


def test_items_seen_in_earlier_runs_are_skipped(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    old = make_item()
    store.mark_seen(old, "scored", 1, canonical_url(old.url), title_key(old.title))
    same_paper_new_version = make_item(url="https://arxiv.org/abs/2612.01234v2")
    syndicated = make_item(url="https://news.example.com/story", source="rss")  # same title, other URL
    new = make_item(title="Parent dashboards for AI tutoring: a field study", url="https://arxiv.org/abs/2612.09999")
    fresh, skipped = drop_seen([same_paper_new_version, syndicated, new], store)
    assert skipped == 2
    assert [i.url for i in fresh] == [new.url]
