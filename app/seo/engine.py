"""
Phase 1 - SEO engine (dependency-free, deterministic, unit-testable).

Responsibilities
  * keyword + bigram extraction (TF with length weighting, user keywords boosted)
  * Flesch reading-ease readability score
  * CamelCase hashtag generation
  * 0-100 SEO score with actionable suggestions
  * platform adaptation (length budget, hashtag cap, link handling, sentence-safe truncation)
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field

from app.platforms.specs import PLATFORM_SPECS

STOPWORDS = frozenset("""
a about above after again all also am an and any are as at be because been before being below between both but by
can could did do does doing down during each few for from further had has have having he her here hers him his how
i if in into is it its just me more most my no nor not now of off on once only or other our out over own same she
should so some such than that the their them then there these they this those through to too under until up very
was we were what when where which while who whom why will with would you your yours get got use using used new
""".split())

WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'\-]+")
SENT_RE = re.compile(r"(?<=[.!?])\s+")
CTA_VERBS = ("learn", "read", "join", "discover", "download", "subscribe", "try", "explore",
             "register", "comment", "share", "follow", "visit", "get started", "sign up")


@dataclass
class SEOReport:
    keywords: list[str]
    hashtags: list[str]
    word_count: int
    readability: float
    score: int
    suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _syllables(word: str) -> int:
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and n > 1 and not word.endswith("le"):
        n -= 1
    return max(n, 1)


def flesch_reading_ease(text: str) -> float:
    words = WORD_RE.findall(text)
    sentences = [s for s in SENT_RE.split(text.strip()) if s]
    if not words or not sentences:
        return 0.0
    syl = sum(_syllables(w) for w in words)
    score = 206.835 - 1.015 * (len(words) / len(sentences)) - 84.6 * (syl / len(words))
    return round(max(0.0, min(100.0, score)), 1)


def extract_keywords(text: str, top_n: int = 8, boost: list[str] | None = None) -> list[str]:
    words = [w.lower() for w in WORD_RE.findall(text)]
    ok = lambda w: w not in STOPWORDS and len(w) >= 2  # noqa: E731
    uni = Counter(w for w in words if ok(w))
    bi = Counter(f"{a} {b}" for a, b in zip(words, words[1:]) if ok(a) and ok(b))

    scores: dict[str, float] = {w: c * (1 + min(len(w), 10) / 20) for w, c in uni.items()}
    scores.update({p: c * 2.5 for p, c in bi.items() if c >= 2})
    for k in boost or []:
        k = k.lower().strip()
        if k:
            scores[k] = scores.get(k, 0) + 100

    ranked = [k for k, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]
    chosen: list[str] = []
    for k in ranked:
        # skip unigrams already covered by a chosen bigram
        if " " not in k and any(k in c.split() for c in chosen if " " in c):
            continue
        chosen.append(k)
        if len(chosen) == top_n:
            break
    return chosen


def make_hashtags(keywords: list[str], limit: int = 10) -> list[str]:
    tags: list[str] = []
    for kw in keywords:
        tag = "#" + "".join(p.capitalize() for p in re.split(r"[\s\-']+", kw) if p)
        if len(tag) > 2 and tag not in tags:
            tags.append(tag)
        if len(tags) == limit:
            break
    return tags


def analyze(text: str, target_keywords: list[str] | None = None) -> SEOReport:
    text = text.strip()
    words = WORD_RE.findall(text)
    wc = len(words)
    keywords = extract_keywords(text, boost=target_keywords)
    hashtags = make_hashtags(keywords)
    readability = flesch_reading_ease(text)
    suggestions: list[str] = []
    score = 0

    # length (25)
    if 40 <= wc <= 250:
        score += 25
    elif wc >= 15:
        score += 15
        suggestions.append("Aim for 40-250 words for best reach on long-form platforms.")
    else:
        score += 5
        suggestions.append("Copy is very short - add context or a takeaway.")

    # readability (25)
    if readability >= 60:
        score += 25
    elif readability >= 40:
        score += 15
        suggestions.append("Shorten sentences / use simpler words to improve readability.")
    else:
        score += 5
        suggestions.append("Text is hard to read - split long sentences.")

    # keyword placement (30)
    head = text[: max(80, len(text) // 5)].lower()
    primary = [k for k in (target_keywords or keywords[:3]) if k]
    hits = sum(1 for k in primary if k.lower() in head)
    score += 30 if primary and hits >= 1 else 10
    if not hits:
        suggestions.append("Move your primary keyword into the first sentence (hook).")

    # call to action (10)
    if any(v in text.lower() for v in CTA_VERBS) or text.rstrip().endswith("?"):
        score += 10
    else:
        suggestions.append("Add a call-to-action or a closing question to drive engagement.")

    # hashtag availability (10)
    score += 10 if len(hashtags) >= 3 else 4
    return SEOReport(keywords, hashtags, wc, readability, min(score, 100), suggestions)


def smart_truncate(text: str, limit: int) -> str:
    """Trim to <= limit chars, preferring sentence then word boundaries, adding an ellipsis."""
    if len(text) <= limit:
        return text
    if limit <= 1:
        return text[:limit]
    cut = text[: limit - 1]
    last_sentence = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if last_sentence > limit * 0.5:
        return cut[: last_sentence + 1]
    last_space = cut.rfind(" ")
    cut = cut[:last_space] if last_space > limit * 0.5 else cut
    return cut.rstrip(" ,;:-") + "…"


def adapt_for_platform(body: str, platform: str, hashtags: list[str], link: str | None = None) -> str:
    spec = PLATFORM_SPECS[platform]
    tags = list(hashtags[: spec.max_hashtags])
    body = body.strip()

    def build(tags_: list[str]) -> str:
        parts = [body]
        if link and spec.supports_links:
            parts.append(link)
        elif link and not spec.supports_links:
            parts.append("🔗 Link in bio")
        if tags_:
            parts.append(" ".join(tags_))
        return "\n\n".join(parts)

    def suffix_len(tags_: list[str]) -> int:
        n = 0
        if link and spec.supports_links:
            n += 2 + (spec.link_cost or len(link))
        elif link:
            n += 2 + len("🔗 Link in bio")
        if tags_:
            n += 2 + len(" ".join(tags_))
        return n

    while tags and spec.text_limit - suffix_len(tags) < 60:
        tags.pop()
    budget = spec.text_limit - suffix_len(tags)
    body = smart_truncate(body, budget)
    return build(tags)
