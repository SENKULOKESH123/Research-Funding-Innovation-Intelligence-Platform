"""Module 8: commercialization recommendations.

The spec asks for research commercialization analysis, productization routes,
licensing opportunities, startup creation advice and industry partnership
suggestions. All of it is derived from the same evidence: how mature the
technology is, how strongly it is protected, how much market pull there is and
whether funding is available.
"""

TRL_TO_ROUTE = [
    (1, "no route yet", "The work is conceptual. Publish first and look for a lab partner."),
    (3, "research collaboration", "Look for an industry sponsored research project to test the idea."),
    (5, "sponsored validation", "Find a partner willing to host a pilot in a relevant environment."),
    (6, "pilot and licensing", "A working prototype can be offered for licensing or a paid pilot."),
    (8, "productization or startup", "The system is nearly qualified. A product or a spin-out is realistic."),
]


def route_for_trl(trl: int) -> tuple[str, str]:
    trl = int(trl or 1)
    label, advice = TRL_TO_ROUTE[0][1], TRL_TO_ROUTE[0][2]
    for floor, name, text in TRL_TO_ROUTE:
        if trl >= floor:
            label, advice = name, text
    return label, advice


def recommend(trl: int, innovation_score: float, patent_strength: int = 0,
              funding_relevance: int = 0, market_potential: int = 0) -> dict:
    """Return a recommendation set for one piece of research.

    Inputs are the same numbers the scoring engine uses, so a recommendation can
    be traced back to the evidence that produced it.
    """
    trl = int(trl or 1)
    route, advice = route_for_trl(trl)
    actions: list[str] = []
    signals: list[str] = []

    if innovation_score >= 70:
        signals.append("innovation score %s is above the 70 threshold" % innovation_score)
    elif innovation_score >= 50:
        signals.append("innovation score %s is mid range" % innovation_score)
    else:
        signals.append("innovation score %s is below 50" % innovation_score)

    if patent_strength >= 60:
        actions.append("Licensing is realistic: file or extend the patent family before disclosure.")
    else:
        actions.append("Protect the idea first: a provisional filing before any pilot or pitch.")

    if trl >= 6 and market_potential >= 60:
        actions.append("Consider a startup: the prototype and the market both support a spin-out.")
    elif trl >= 6:
        actions.append("Run a paid pilot with one industry partner instead of building a team.")
    elif trl >= 4:
        actions.append("Partner with an industry lab to move the work into a relevant environment.")

    if funding_relevance >= 60:
        actions.append("Apply to matching funding calls now: relevance scores are high.")
    else:
        actions.append("Widen the funding search: current relevance scores are low.")

    actions.append("Productization path: %s" % advice.lower())

    if patent_strength >= 40:
        licensing = "license out to an established manufacturer"
    elif trl >= 7:
        licensing = "license the implementation while keeping the research rights"
    else:
        licensing = "not ready to license yet"

    partnerships = []
    if trl <= 5:
        partnerships.append("university industry liaison office")
    if market_potential >= 60:
        partnerships.append("a lead customer willing to co-fund a pilot")
    if patent_strength >= 50:
        partnerships.append("a technology transfer office for licensing terms")
    if not partnerships:
        partnerships.append("a local incubator for mentoring and seed grants")

    return {
        "recommended_route": route,
        "advice": advice,
        "actions": actions,
        "licensing": licensing,
        "partnerships": partnerships,
        "signals": signals,
        "startup_ready": bool(trl >= 6 and market_potential >= 60 and innovation_score >= 60),
    }
