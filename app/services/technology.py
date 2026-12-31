"""Module 6: technology intelligence.

Maturity, adoption and momentum are read off the evidence the platform already
holds: the TRL distribution of related papers, patent activity, and how recently
the topic appears. Competitive monitoring lists who is filing in a domain.
"""

from collections import Counter, defaultdict

MATURITY_BY_MEAN_TRL = [
    (1.5, "concept"),
    (3.0, "research"),
    (4.5, "lab validated"),
    (6.0, "prototype"),
    (7.5, "pilot"),
    (9.1, "operational"),
]


def maturity_label(mean_trl: float) -> str:
    for ceiling, label in MATURITY_BY_MEAN_TRL:
        if mean_trl < ceiling:
            return label
    return "operational"


def _matches(keywords, wanted) -> bool:
    if not wanted:
        return True
    left = {str(k).lower() for k in keywords or []}
    return bool(left & {str(w).lower() for w in wanted})


def technology_overview(name: str, papers, patents, keywords=None) -> dict:
    """Maturity, adoption and momentum for one technology."""
    wanted = keywords or [name]
    related_papers = [p for p in papers if _matches(p.keywords, wanted)]
    related_patents = [p for p in patents if _matches(p.keywords, wanted)]

    trls = []
    for paper in related_papers:
        if paper.trl:
            trls.append(int(paper.trl))
    mean_trl = round(sum(trls) / len(trls), 2) if trls else 1.0

    years = Counter(int(p.year) for p in related_papers if p.year)
    patent_years = Counter(int(p.year) for p in related_patents if p.year)
    recent_years = sorted(years)[-3:]
    recent_papers = sum(years[y] for y in recent_years) if recent_years else 0

    citations = sum(p.citations or 0 for p in related_papers)
    patent_citations = sum(p.citations or 0 for p in related_patents)

    adoption = min(100, int(round(
        (len(related_papers) * 8) + (len(related_patents) * 10) + (mean_trl * 5)
    )))
    growth = min(100, int(round(
        (recent_papers * 12) + (citations / 25.0) + (patent_citations / 40.0)
    )))
    return {
        "technology": name,
        "keywords": sorted(left.lower() for left in wanted),
        "papers": len(related_papers),
        "patents": len(related_patents),
        "patent_holders": top_holders(related_patents, 3),
        "mean_trl": mean_trl,
        "maturity_stage": maturity_label(mean_trl),
        "adoption_score": adoption,
        "growth_score": growth,
        "citations": citations,
        "patent_citations": patent_citations,
        "years": sorted(years),
        "activity_by_year": {str(y): years[y] for y in sorted(years)},
        "signals": [
            "%d related papers, %d related patents" % (len(related_papers), len(related_patents)),
            "mean TRL %s across %d scored papers" % (mean_trl, len(trls)),
            "adoption %d/100, growth %d/100" % (adoption, growth),
        ],
    }


def top_holders(patents, limit: int = 5) -> list:
    """Competitive monitoring: who files most in a set of patents."""
    counts = Counter((p.assignee or "unassigned") for p in patents)
    rows = []
    for assignee, count in counts.most_common(limit):
        group = [p for p in patents if (p.assignee or "unassigned") == assignee]
        years = sorted({int(p.year) for p in group if p.year})
        rows.append({
            "assignee": assignee,
            "patents": count,
            "years": years,
            "citations": sum(p.citations or 0 for p in group),
        })
    return rows


def emerging_technologies(papers, patents, limit: int = 5) -> list:
    """Keywords that appear late in the record relative to everything else."""
    paper_years = defaultdict(set)
    for paper in papers:
        for word in (paper.keywords or []):
            if paper.year:
                paper_years[word.lower()].add(int(paper.year))
    if not papers:
        return []
    all_years = sorted({int(p.year) for p in papers if p.year})
    if not all_years:
        return []
    latest = all_years[-1]
    rows = []
    for word, years in paper_years.items():
        if years and min(years) >= latest - 1:
            patent_count = len([p for p in patents if _matches(p.keywords, [word])])
            rows.append({
                "technology": word,
                "first_year": min(years),
                "papers": len([p for p in papers if word in [k.lower() for k in (p.keywords or [])]]),
                "patents": patent_count,
            })
    rows.sort(key=lambda r: (-r["papers"], -r["patents"], r["technology"]))
    return rows[:limit]


def opportunity_radar(papers, patents, grants, limit: int = 5) -> list:
    """Topics that have research, protection and funding at the same time."""
    topics = Counter()
    for paper in papers:
        for word in (paper.keywords or []):
            topics[word.lower()] += 1
    rows = []
    for topic, paper_count in topics.items():
        patent_count = len([p for p in patents if _matches(p.keywords, [topic])])
        grant_count = len([g for g in grants if _matches(g.themes, [topic])])
        if patent_count and grant_count:
            rows.append({
                "topic": topic,
                "papers": paper_count,
                "patents": patent_count,
                "grants": grant_count,
                "opportunity_score": min(100, paper_count * 6 + patent_count * 12 + grant_count * 14),
            })
    rows.sort(key=lambda r: (-r["opportunity_score"], r["topic"]))
    return rows[:limit]
