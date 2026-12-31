"""Paper insights: keyword extraction, trend aggregation, theme grouping."""

from collections import Counter, defaultdict

from app.services.patents import STOPWORDS


def extract_keywords(text: str, limit: int = 8) -> list:
    counts = Counter()
    for word in (text or "").replace(",", " ").replace(".", " ").split():
        cleaned = "".join(ch for ch in word.lower() if ch.isalnum() or ch == "-").strip("-")
        if len(cleaned) > 3 and cleaned not in STOPWORDS:
            counts[cleaned] += 1
    return [word for word, _ in counts.most_common(limit)]


def group_by_theme(papers, limit: int = 6) -> list:
    """Group papers by overlapping keywords and name each theme."""
    buckets = defaultdict(list)
    for paper in papers:
        words = set(getattr(paper, "keywords", None) or extract_keywords(getattr(paper, "abstract", ""), 5))
        if not words:
            buckets["unclassified"].append(paper.id)
            continue
        for word in sorted(words)[:2]:
            buckets[word].append(paper.id)
    themes = [
        {"theme": name, "papers": sorted(ids), "count": len(ids)}
        for name, ids in buckets.items()
    ]
    themes.sort(key=lambda t: (-t["count"], t["theme"]))
    return themes[:limit]


def year_trend(papers) -> dict:
    """Papers per year, for the trend chart."""
    counts = Counter()
    for paper in papers:
        if paper.year:
            counts[int(paper.year)] += 1
    return {"years": sorted(counts), "counts": [counts[y] for y in sorted(counts)]}


def top_venues(papers, limit: int = 5) -> list:
    counts = Counter((paper.venue or "unknown") for paper in papers)
    return [{"venue": venue, "papers": count} for venue, count in counts.most_common(limit)]


def citation_summary(papers) -> dict:
    if not papers:
        return {"total": 0, "mean": 0.0, "max": 0, "most_cited": None}
    values = [paper.citations or 0 for paper in papers]
    top = max(papers, key=lambda p: p.citations or 0)
    return {
        "total": sum(values),
        "mean": round(sum(values) / len(values), 2),
        "max": max(values),
        "most_cited": {"id": top.id, "title": top.title, "citations": top.citations},
    }
