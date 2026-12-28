from app.seo import engine as seo

TEXT = ("Edge AI is changing how IoT devices work. Edge AI lets sensors decide locally, cutting latency. "
        "Learn how edge AI reduces cloud costs and improves privacy for industrial IoT teams.")


def test_keywords_and_hashtags():
    kws = seo.extract_keywords(TEXT)
    assert "edge ai" in kws
    assert "#EdgeAi" in seo.make_hashtags(kws)


def test_report_scores_in_range():
    r = seo.analyze(TEXT, ["edge ai"])
    assert 0 <= r.score <= 100 and r.word_count > 20


def test_twitter_respects_limit_with_link():
    out = seo.adapt_for_platform(TEXT * 5, "twitter", ["#EdgeAi", "#IoT", "#Cloud"], "https://example.com/a/very/long/url")
    effective = len(out) - len("https://example.com/a/very/long/url") + 23
    assert effective <= 280


def test_instagram_replaces_link():
    out = seo.adapt_for_platform(TEXT, "instagram", ["#A"], "https://x.io")
    assert "Link in bio" in out and "https://x.io" not in out
