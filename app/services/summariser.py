"""Paper summarisation.

Extractive by default: picks the sentences that carry the most frequent content
words, which needs no external service. If OPENAI_API_KEY is set, an abstractive
summary is requested and the extractive one is kept as a fallback.
"""

import re
from collections import Counter

from app.core.config import OPENAI_API_KEY, OPENAI_MODEL
from app.services.patents import STOPWORDS

SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list:
    return [s.strip() for s in SENTENCE_RE.split(text or "") if s.strip()]


def extractive_summary(text: str, max_sentences: int = 3) -> str:
    sentences = split_sentences(text)
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    words = [
        "".join(ch for ch in w.lower() if ch.isalnum())
        for w in (text or "").split()
    ]
    frequency = Counter(w for w in words if len(w) > 3 and w not in STOPWORDS)

    scored = []
    for index, sentence in enumerate(sentences):
        tokens = ["".join(ch for ch in w.lower() if ch.isalnum()) for w in sentence.split()]
        score = sum(frequency.get(t, 0) for t in tokens) / (len(tokens) or 1)
        scored.append((score, index, sentence))

    keep = sorted(scored, key=lambda item: -item[0])[:max_sentences]
    keep.sort(key=lambda item: item[1])  # restore reading order
    return " ".join(sentence for _, _, sentence in keep)


def summarise(text: str, max_sentences: int = 3) -> dict:
    """Return {summary, method}. Never raises on a missing API key."""
    if OPENAI_API_KEY:
        try:
            summary = _llm_summary(text)
            if summary:
                return {"summary": summary, "method": "llm", "model": OPENAI_MODEL}
        except Exception:  # network, quota, bad key: fall through
            pass
    return {"summary": extractive_summary(text, max_sentences), "method": "extractive"}


def _llm_summary(text: str) -> str:
    import json
    import urllib.request

    body = json.dumps({
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": "Summarise the abstract in at most three plain sentences. No preamble."},
            {"role": "user", "content": text[:6000]},
        ],
        "temperature": 0.2,
    }).encode()
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={"Authorization": "Bearer %s" % OPENAI_API_KEY, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        payload = json.loads(response.read().decode())
    return payload["choices"][0]["message"]["content"].strip()
