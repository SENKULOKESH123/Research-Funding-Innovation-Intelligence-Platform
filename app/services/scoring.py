"""Innovation scoring engine.

The weighted model is the one fixed in the internship specification:

    Innovation Score = Research Novelty 30%
                     + Patent Strength  20%
                     + Technology Maturity 15%
                     + Market Potential 20%
                     + Funding Relevance 15%

Each component is entered on a 0-100 scale and the weights are returned with the
result so a score can be explained in a review meeting rather than trusted.
"""

WEIGHTS = {
    "research_novelty": 0.30,
    "patent_strength": 0.20,
    "technology_maturity": 0.15,
    "market_potential": 0.20,
    "funding_relevance": 0.15,
}

LABELS = {
    "research_novelty": "Research novelty",
    "patent_strength": "Patent strength",
    "technology_maturity": "Technology maturity",
    "market_potential": "Market potential",
    "funding_relevance": "Funding relevance",
}


def band(score: float) -> str:
    """Readable verdict for an overall score."""
    if score >= 80:
        return "high potential"
    if score >= 65:
        return "promising"
    if score >= 50:
        return "early stage"
    return "needs development"


def validate_weights(weights: dict) -> dict:
    if set(weights) != set(WEIGHTS):
        raise ValueError("weights must cover exactly: %s" % ", ".join(sorted(WEIGHTS)))
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-9:
        raise ValueError("weights must total 1.0, got %s" % total)
    for name, value in weights.items():
        if value < 0:
            raise ValueError("weight for %s cannot be negative" % name)
    return weights


def innovation_score(components: dict, weights: dict | None = None) -> dict:
    """Weighted score out of 100 with a per component breakdown.

    components: {research_novelty: 0-100, patent_strength: 0-100, ...}
    """
    weights = validate_weights(weights or dict(WEIGHTS))
    missing = [name for name in WEIGHTS if name not in components]
    if missing:
        raise ValueError("missing components: %s" % ", ".join(missing))

    breakdown = []
    total = 0.0
    for name, weight in weights.items():
        raw = float(components[name])
        if not 0 <= raw <= 100:
            raise ValueError("%s must be between 0 and 100" % name)
        contribution = raw * weight
        total += contribution
        breakdown.append({
            "component": name,
            "label": LABELS[name],
            "input": round(raw, 1),
            "weight_percent": round(weight * 100, 1),
            "contribution": round(contribution, 2),
        })

    overall = round(total, 1)
    breakdown.sort(key=lambda row: -row["contribution"])
    return {
        "score": overall,
        "band": band(overall),
        "breakdown": breakdown,
        "weights": {k: round(v * 100, 1) for k, v in weights.items()},
        "top_driver": breakdown[0]["label"],
        "weakest": breakdown[-1]["label"],
    }


def novelty_from_citations(citations: int, year: int | None = None, current_year: int = 2026) -> int:
    """Cheap, explainable novelty signal from a paper record.

    A paper that is recent and lightly cited is more novel than a well worn one.
    """
    citations = max(0, int(citations or 0))
    age = 1
    if year:
        age = max(1, current_year - int(year) + 1)
    velocity = citations / age
    if velocity < 2:
        base = 85
    elif velocity < 10:
        base = 70
    elif velocity < 30:
        base = 55
    elif velocity < 80:
        base = 40
    else:
        base = 25
    return max(0, min(100, base))
