"""Module 4: research trend intelligence.

Everything here is counting and simple growth arithmetic on the record itself,
so a trend claim can be checked by hand. No model, no hidden state.
"""

from collections import Counter, defaultdict


def papers_per_year(papers) -> dict:
    counts = Counter()
    for paper in papers:
        if getattr(paper, "year", None):
            counts[int(paper.year)] += 1
    years = sorted(counts)
    return {"years": years, "counts": [counts[y] for y in years]}


def keyword_trend(papers, limit: int = 10) -> list:
    """Keywords that grew between the earlier and later half of the record."""
    dated = [p for p in papers if getattr(p, "year", None)]
    if not dated:
        return []
    years = sorted({int(p.year) for p in dated})
    if len(years) == 1:
        split = years[0]
        early = [p for p in dated if int(p.year) <= split]
        late = [p for p in dated if int(p.year) > split]
    else:
        middle = years[len(years) // 2]
        early = [p for p in dated if int(p.year) < middle]
        late = [p for p in dated if int(p.year) >= middle]

    early_counts = Counter(w.lower() for p in early for w in (p.keywords or []))
    late_counts = Counter(w.lower() for p in late for w in (p.keywords or []))
    rows = []
    for word in set(early_counts) | set(late_counts):
        before, after = early_counts[word], late_counts[word]
        rows.append({
            "keyword": word,
            "early": before,
            "late": after,
            "delta": after - before,
        })
    rows.sort(key=lambda r: (-r["delta"], -r["late"], r["keyword"]))
    return rows[:limit]


def emerging_topics(papers, limit: int = 5) -> list:
    """Topics present only in the most recent year of the record."""
    dated = [p for p in papers if getattr(p, "year", None)]
    if not dated:
        return []
    latest = max(int(p.year) for p in dated)
    recent = Counter(w.lower() for p in dated if int(p.year) == latest for w in (p.keywords or []))
    earlier = Counter(w.lower() for p in dated if int(p.year) < latest for w in (p.keywords or []))
    emerging = [
        {"topic": word, "papers": count, "first_year": latest}
        for word, count in recent.items()
        if earlier.get(word, 0) == 0
    ]
    emerging.sort(key=lambda r: (-r["papers"], r["topic"]))
    return emerging[:limit]


def hotspots(papers, limit: int = 5) -> list:
    """Topics with the highest total activity, weighted by citation count."""
    totals = Counter()
    citations = defaultdict(int)
    for paper in papers:
        for word in (paper.keywords or []):
            key = word.lower()
            totals[key] += 1
            citations[key] += paper.citations or 0
    rows = [
        {"topic": word, "papers": count, "citations": citations[word],
         "citation_mean": round(citations[word] / count, 1)}
        for word, count in totals.items()
    ]
    rows.sort(key=lambda r: (-r["papers"], -r["citations"], r["topic"]))
    return rows[:limit]


def domain_trends(papers, limit: int = 6) -> list:
    """Domain level activity, where a paper's domain is its first keyword."""
    buckets = defaultdict(list)
    for paper in papers:
        keywords = paper.keywords or []
        domain = keywords[0].lower() if keywords else "unclassified"
        buckets[domain].append(paper)
    rows = []
    for domain, group in buckets.items():
        years = sorted({int(p.year) for p in group if p.year})
        rows.append({
            "domain": domain,
            "papers": len(group),
            "years": years,
            "citations": sum(p.citations or 0 for p in group),
            "active": bool(years),
        })
    rows.sort(key=lambda r: (-r["papers"], r["domain"]))
    return rows[:limit]


def citation_analytics(papers) -> dict:
    """Citation distribution, used for the dashboard cards."""
    if not papers:
        return {"total": 0, "mean": 0.0, "median": 0, "max": 0, "top": []}
    values = sorted((p.citations or 0) for p in papers)
    middle = len(values) // 2
    median = values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
    top = sorted(papers, key=lambda p: -(p.citations or 0))[:5]
    return {
        "total": sum(values),
        "mean": round(sum(values) / len(values), 2),
        "median": median,
        "max": max(values),
        "top": [
            {"id": p.id, "title": p.title, "citations": p.citations or 0,
             "citations_per_year": round((p.citations or 0) / max(1, 2026 - (p.year or 2026) + 1), 1)}
            for p in top
        ],
    }
