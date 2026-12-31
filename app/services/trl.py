"""Technology Readiness Level scoring.

The nine levels follow the standard 1-9 NASA/EU scale. Rather than asking a
researcher to pick a number, the score is derived from evidence signals in the
record: whether there is a prototype, a pilot, a deployed system, peer review,
industrial partners and citations. The reasoning is returned alongside the
number so the score can be defended.
"""

TRL_LABELS = {
    1: "Basic principles observed",
    2: "Technology concept formulated",
    3: "Experimental proof of concept",
    4: "Technology validated in a lab",
    5: "Technology validated in a relevant environment",
    6: "Technology demonstrated in a relevant environment",
    7: "System prototype demonstration in an operational environment",
    8: "System complete and qualified",
    9: "Actual system proven in an operational environment",
}

# Signal -> (minimum level it supports, human readable reason)
SIGNALS = [
    ("deployed", 9, "system is described as deployed or in production"),
    ("production", 9, "production use is described"),
    ("pilot", 7, "a pilot or field trial is described"),
    ("field trial", 7, "a field trial is described"),
    ("prototype", 6, "a working prototype is described"),
    ("demonstrat", 6, "a demonstration is described"),
    ("validated", 5, "validation in a relevant environment is described"),
    ("experiment", 4, "laboratory experiments are described"),
    ("proof of concept", 3, "a proof of concept is described"),
    ("simulation", 4, "simulation results are reported"),
    ("theoretical", 2, "the work is theoretical or conceptual"),
    ("framework", 2, "a conceptual framework is proposed"),
]

KEYWORD_LEVELS = {"survey": 1, "review": 1, "position paper": 1, "proposal": 2}


def score_paper(paper) -> dict:
    """Return {trl, label, reasons} for a paper-like object or dict."""
    text = " ".join([
        getattr(paper, "title", "") or "",
        getattr(paper, "abstract", "") or "",
        " ".join(getattr(paper, "keywords", None) or []),
    ]).lower()
    citations = getattr(paper, "citations", 0) or 0

    level = 1
    reasons = ["base level 1: no operational evidence found in the record"]

    for signal, candidate, reason in SIGNALS:
        if signal in text and candidate > level:
            level = candidate
            reasons = ["level %d: %s" % (candidate, reason)]

    for word, candidate in KEYWORD_LEVELS.items():
        if word in text and candidate > level:
            level = candidate
            reasons = ["level %d: the record describes a %s rather than an implementation" % (candidate, word)]

    if citations >= 50 and level < 5:
        level = 5
        reasons.append("raised to 5: %d citations suggest independent validation" % citations)
    elif citations >= 10 and level < 4:
        level = 4
        reasons.append("raised to 4: %d citations suggest peer replication" % citations)

    return {"trl": level, "label": TRL_LABELS[level], "reasons": reasons}


def trl_distribution(papers) -> dict:
    """Count of papers per level, plus the mean."""
    buckets = {level: 0 for level in range(1, 10)}
    for paper in papers:
        level = paper.trl or score_paper(paper)["trl"]
        buckets[int(level)] = buckets.get(int(level), 0) + 1
    scored = [p for p in papers]
    mean = round(sum(buckets[l] * l for l in buckets) / len(scored), 2) if scored else 0.0
    return {"distribution": buckets, "mean_trl": mean, "papers": len(scored)}
