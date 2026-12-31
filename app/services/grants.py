"""Grant discovery: match funding calls to papers and researcher themes."""

from datetime import date


def parse_deadline(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def score_grant(grant, themes: list) -> dict:
    """Relevance of a grant to a set of themes, with an explanation."""
    wanted = {t.strip().lower() for t in themes if t and t.strip()}
    offered = {t.strip().lower() for t in (grant.themes or [])}
    if not wanted:
        overlap = []
    else:
        overlap = sorted(wanted & offered)

    deadline = parse_deadline(grant.deadline)
    days_left = (deadline - date.today()).days if deadline else None
    open_now = days_left is None or days_left >= 0

    score = 0.0
    if wanted:
        score += 60.0 * (len(overlap) / len(wanted))
    if open_now:
        score += 20.0
    if grant.amount_inr:
        # larger calls score slightly higher, capped so money cannot dominate fit
        score += min(20.0, grant.amount_inr / 2_500_000 * 20.0)
    if days_left is not None and 0 <= days_left <= 30:
        score += 10.0

    reasons = []
    if overlap:
        reasons.append("matches themes: %s" % ", ".join(overlap))
    else:
        reasons.append("no theme overlap")
    if days_left is None:
        reasons.append("no deadline listed")
    elif open_now:
        reasons.append("%d days left to apply" % days_left)
    else:
        reasons.append("deadline passed %d days ago" % abs(days_left))
    if grant.amount_inr:
        reasons.append("funding %.1f lakh INR" % (grant.amount_inr / 100_000))

    return {
        "grant_id": grant.id,
        "title": grant.title,
        "funder": grant.funder,
        "score": round(min(100.0, score), 1),
        "open": open_now,
        "days_left": days_left,
        "overlap": overlap,
        "reasons": reasons,
    }


def rank_grants(grants, themes: list, only_open: bool = False) -> list:
    ranked = []
    for grant in grants:
        result = score_grant(grant, themes)
        if only_open and not result["open"]:
            continue
        ranked.append(result)
    ranked.sort(key=lambda r: (-r["score"], r["grant_id"]))
    return ranked
