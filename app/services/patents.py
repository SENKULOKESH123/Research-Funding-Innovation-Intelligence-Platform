"""Patent keyword clustering.

Patents are clustered by keyword overlap using Jaccard similarity and a simple
agglomerative pass. No scikit-learn, no sentence-transformers: for a few hundred
patents this is fast, explainable, and every cluster has a readable name from
its most common keywords.
"""

from collections import Counter

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "system", "method",
    "apparatus", "device", "using", "based", "thereof", "wherein", "a", "an", "of", "to", "in", "on",
}


def terms(patent) -> set:
    words = set()
    for field in (getattr(patent, "keywords", None) or [], (getattr(patent, "title", "") or "").split()):
        for word in field:
            cleaned = "".join(ch for ch in str(word).lower() if ch.isalnum() or ch == "-").strip("-")
            if cleaned and len(cleaned) > 2 and cleaned not in STOPWORDS:
                words.add(cleaned)
    return words


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cluster_patents(patents, threshold: float = 0.18) -> list:
    """Agglomerative clustering on Jaccard similarity.

    Returns a list of dicts: {cluster_id, patents: [ids], keywords: [...], size}.
    Patents with no keyword overlap stay in their own singleton cluster.
    """
    patents = list(patents)
    if not patents:
        return []

    term_sets = {p.id: terms(p) for p in patents}
    clusters = [[p] for p in patents]

    changed = True
    while changed:
        changed = False
        best = (None, None, 0.0)
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                left = set().union(*(term_sets[p.id] for p in clusters[i]))
                right = set().union(*(term_sets[p.id] for p in clusters[j]))
                similarity = jaccard(left, right)
                if similarity > best[2]:
                    best = (i, j, similarity)
        if best[0] is not None and best[2] >= threshold:
            i, j, _ = best
            clusters[i].extend(clusters[j])
            del clusters[j]
            changed = True

    clusters.sort(key=lambda group: (-len(group), min(p.id for p in group)))
    result = []
    for index, group in enumerate(clusters, start=1):
        counter = Counter()
        for patent in group:
            counter.update(term_sets[patent.id])
        result.append({
            "cluster_id": index,
            "patents": sorted(p.id for p in group),
            "titles": [p.title for p in sorted(group, key=lambda p: p.id)],
            "keywords": [word for word, _ in counter.most_common(6)],
            "size": len(group),
        })
    return result


def assign_clusters(db, patents, threshold: float = 0.18) -> list:
    """Cluster and persist cluster_id on each patent."""
    clusters = cluster_patents(patents, threshold)
    by_id = {p.id: p for p in patents}
    for cluster in clusters:
        for patent_id in cluster["patents"]:
            if patent_id in by_id:
                by_id[patent_id].cluster_id = cluster["cluster_id"]
    db.commit()
    return clusters
