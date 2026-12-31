"""Module 6, 7 and 8: technology intelligence, innovation scoring, commercialization."""

from app.services.commercial import recommend, route_for_trl
from app.services.scoring import (
    WEIGHTS, band, innovation_score, novelty_from_citations, validate_weights,
)
from tests.conftest import add_grant, add_paper, add_patent, auth, researcher_token


# ---------- the weighted model


def test_the_weights_match_the_specified_model():
    assert WEIGHTS == {
        "research_novelty": 0.30,
        "patent_strength": 0.20,
        "technology_maturity": 0.15,
        "market_potential": 0.20,
        "funding_relevance": 0.15,
    }
    assert round(sum(WEIGHTS.values()), 10) == 1.0


def test_an_all_hundred_input_scores_one_hundred():
    result = innovation_score({name: 100 for name in WEIGHTS})
    assert result["score"] == 100.0
    assert result["band"] == "high potential"


def test_an_all_zero_input_scores_zero():
    result = innovation_score({name: 0 for name in WEIGHTS})
    assert result["score"] == 0.0
    assert result["band"] == "needs development"


def test_the_weighted_sum_is_exact():
    result = innovation_score({
        "research_novelty": 80, "patent_strength": 40, "technology_maturity": 60,
        "market_potential": 70, "funding_relevance": 50,
    })
    # 80*.30 + 40*.20 + 60*.15 + 70*.20 + 50*.15 = 24 + 8 + 9 + 14 + 7.5
    assert result["score"] == 62.5
    contributions = {row["component"]: row["contribution"] for row in result["breakdown"]}
    assert contributions["research_novelty"] == 24.0
    assert contributions["funding_relevance"] == 7.5


def test_the_breakdown_is_ordered_by_contribution(client):
    result = innovation_score({
        "research_novelty": 90, "patent_strength": 10, "technology_maturity": 10,
        "market_potential": 10, "funding_relevance": 10,
    })
    assert result["breakdown"][0]["component"] == "research_novelty"
    assert result["top_driver"] == "Research novelty"
    assert result["weakest"] == "Funding relevance"


def test_bands_follow_the_documented_thresholds():
    assert band(85) == "high potential"
    assert band(70) == "promising"
    assert band(55) == "early stage"
    assert band(20) == "needs development"


def test_weights_must_total_one():
    broken = dict(WEIGHTS)
    broken["research_novelty"] = 0.50
    try:
        validate_weights(broken)
        raise AssertionError("weights totalling 1.2 should be rejected")
    except ValueError as error:
        assert "1.0" in str(error)


def test_a_missing_component_is_rejected(client):
    token = researcher_token(client)
    response = client.post("/api/innovation-score", json={
        "research_novelty": 80, "patent_strength": 40, "technology_maturity": 60,
        "market_potential": 70,
    }, headers=auth(token))
    assert response.status_code == 422


def test_components_outside_zero_to_hundred_are_rejected(client):
    token = researcher_token(client)
    assert client.post("/api/innovation-score", json={
        "research_novelty": 130, "patent_strength": 40, "technology_maturity": 60,
        "market_potential": 70, "funding_relevance": 50,
    }, headers=auth(token)).status_code == 422


def test_score_endpoint_records_the_run(client):
    token = researcher_token(client)
    body = client.post("/api/innovation-score", json={
        "research_novelty": 80, "patent_strength": 40, "technology_maturity": 60,
        "market_potential": 70, "funding_relevance": 50,
    }, headers=auth(token)).json()
    assert body["score"] == 62.5
    assert body["weights"]["research_novelty"] == 30.0


def test_weights_endpoint_publishes_the_model(client):
    token = researcher_token(client)
    body = client.get("/api/innovation-score/weights", headers=auth(token)).json()
    assert body["total"] == 100.0
    assert body["weights"]["research_novelty"] == 30.0


def test_novelty_falls_as_citations_accumulate():
    assert novelty_from_citations(0, 2026) == 85      # no citations yet
    assert novelty_from_citations(30, 2026) == 40     # 30 per year
    assert novelty_from_citations(1200, 2016) == 25   # 109 per year, well worn


def test_scoring_a_paper_derives_novelty_from_its_citations(client):
    token = researcher_token(client)
    paper = add_paper(client, token, citations=2, year=2026)
    body = client.post("/api/innovation-score/paper/%d" % paper["id"], json={
        "paper_id": paper["id"], "patent_strength": 40, "technology_maturity": 60,
        "market_potential": 70, "funding_relevance": 50,
    }, headers=auth(token)).json()
    assert body["novelty_note"] == "2 citations in 2026"
    assert body["score"] > 0


def test_scoring_a_missing_paper_is_404(client):
    token = researcher_token(client)
    assert client.post("/api/innovation-score/paper/4242", json={"paper_id": 4242},
                       headers=auth(token)).status_code == 404


def test_portfolio_scores_every_paper_and_ranks_it(client):
    token = researcher_token(client)
    add_paper(client, token)
    add_paper(client, token, title="Theoretical framework for funding policy", doi="10.1000/two",
              year=2026, keywords=["funding", "policy"], citations=0, trl=3)
    body = client.get("/api/innovation-score/portfolio", headers=auth(token)).json()
    assert body["total"] == 2
    assert body["portfolio"][0]["score"] >= body["portfolio"][1]["score"]
    assert body["mean_score"] > 0


# ---------- commercialization


def test_route_mapping_follows_readiness():
    assert route_for_trl(1)[0] == "no route yet"
    assert route_for_trl(5)[0] == "sponsored validation"
    assert route_for_trl(6)[0] == "pilot and licensing"
    assert route_for_trl(9)[0] == "productization or startup"


def test_a_mature_well_funded_idea_is_marked_startup_ready():
    result = recommend(trl=8, innovation_score=78, patent_strength=70,
                       funding_relevance=80, market_potential=75)
    assert result["startup_ready"] is True
    assert result["recommended_route"] == "productization or startup"
    assert any("Licensing is realistic" in action for action in result["actions"])


def test_an_early_idea_gets_research_advice_not_startup_advice():
    result = recommend(trl=2, innovation_score=35, patent_strength=10,
                       funding_relevance=20, market_potential=15)
    assert result["startup_ready"] is False
    assert "university industry liaison office" in result["partnerships"]
    assert any("Protect the idea first" in action for action in result["actions"])


def test_commercialization_endpoint_scores_and_recommends(client):
    token = researcher_token(client)
    body = client.post("/api/commercialization?trl=7", json={
        "research_novelty": 85, "patent_strength": 70, "technology_maturity": 75,
        "market_potential": 80, "funding_relevance": 65,
    }, headers=auth(token)).json()
    assert body["score"] > 70
    assert body["startup_ready"] is True
    assert body["licensing"]


def test_commercialization_for_a_paper_uses_related_evidence(client):
    token = researcher_token(client)
    paper = add_paper(client, token, trl=7)
    add_patent(client, token, keywords=["solar", "microgrid"])
    add_grant(client, token, themes=["solar", "microgrid"])
    body = client.get("/api/commercialization/paper/%d" % paper["id"],
                      headers=auth(token)).json()
    assert body["related_patents"] == 1
    assert body["related_grants"] == 1
    assert body["recommended_route"]
    assert body["trl"] == 7


def test_commercialization_portfolio_counts_routes(client):
    token = researcher_token(client)
    add_paper(client, token)
    add_paper(client, token, title="Blood donors over SMS", doi="10.1000/blood.1",
              keywords=["blood", "donor"], trl=9, citations=9)
    body = client.get("/api/commercialization/portfolio", headers=auth(token)).json()
    assert body["total"] == 2
    assert sum(route["papers"] for route in body["routes"]) == 2


# ---------- technology intelligence


def test_technology_overview_reads_maturity_from_the_evidence(client):
    token = researcher_token(client)
    add_paper(client, token, trl=7)
    add_paper(client, token, title="Microgrid pilot results", doi="10.1000/two",
              keywords=["solar", "microgrid"], trl=8)
    add_patent(client, token)
    body = client.get("/api/technologies/solar", headers=auth(token)).json()
    assert body["papers"] == 2
    assert body["patents"] == 1
    assert body["mean_trl"] == 7.5
    assert body["maturity_stage"] in {"pilot", "operational"}
    assert body["adoption_score"] > 0 and body["growth_score"] > 0
    assert body["signals"]


def test_a_technology_can_be_registered_and_listed(client):
    token = researcher_token(client)
    created = client.post("/api/technologies", json={
        "name": "Solar microgrid", "domain": "Energy",
        "description": "Distributed generation and load control.",
        "maturity_stage": "pilot", "adoption_score": 62, "growth_score": 71,
        "keywords": ["solar", "microgrid"],
    }, headers=auth(token))
    assert created.status_code == 201
    assert client.post("/api/technologies", json={"name": "Solar microgrid"},
                       headers=auth(token)).status_code == 409
    listed = client.get("/api/technologies", headers=auth(token)).json()
    assert listed["total"] == 1


def test_emerging_technologies_come_from_the_latest_years(client):
    token = researcher_token(client)
    add_paper(client, token, year=2023, doi="10.1000/old", keywords=["hydrogen"])
    add_paper(client, token, year=2026, doi="10.1000/new", keywords=["solar", "microgrid"])
    body = client.get("/api/technologies/emerging", headers=auth(token)).json()
    names = {row["technology"] for row in body["emerging"]}
    assert "solar" in names
    assert "hydrogen" not in names


def test_opportunity_radar_needs_research_protection_and_funding(client):
    token = researcher_token(client)
    add_paper(client, token)
    add_patent(client, token, keywords=["solar", "microgrid"])
    add_grant(client, token, themes=["solar", "microgrid"])
    add_paper(client, token, title="Unfunded topic", doi="10.1000/lonely",
              keywords=["poetry"], trl=2)
    body = client.get("/api/technologies/opportunities", headers=auth(token)).json()
    topics = {row["topic"] for row in body["opportunities"]}
    assert "solar" in topics
    assert "poetry" not in topics
    assert body["opportunities"][0]["opportunity_score"] > 0
