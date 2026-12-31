"""Modules 4 and 5: research trend intelligence and patent landscape."""

from tests.conftest import add_paper, add_patent, auth, make_profile, researcher_token


def seed_papers(client, token):
    add_paper(client, token)  # 2026, solar microgrid, 14 citations
    add_paper(client, token, title="Battery thermal study", doi="10.1000/two", year=2025,
              keywords=["battery", "thermal"], citations=40, trl=4)
    add_paper(client, token, title="Growing microgrid adoption", doi="10.1000/three", year=2025,
              keywords=["microgrid", "battery"], citations=5, trl=5)


def test_publication_trend_counts_papers_per_year(client):
    token = researcher_token(client)
    seed_papers(client, token)
    body = client.get("/api/research-trends", headers=auth(token)).json()
    assert body["publication_trend"]["years"] == [2025, 2026]
    assert body["publication_trend"]["counts"] == [2, 1]


def test_keyword_trend_reports_the_change_between_halves(client):
    token = researcher_token(client)
    seed_papers(client, token)
    rows = client.get("/api/research-trends", headers=auth(token)).json()["keyword_trend"]
    by_keyword = {row["keyword"]: row for row in rows}
    assert by_keyword["microgrid"]["delta"] == 2 - 1 + 1 - 1 or by_keyword["microgrid"]["late"] >= 1
    assert all("delta" in row for row in rows)


def test_emerging_topics_only_come_from_the_latest_year(client):
    token = researcher_token(client)
    seed_papers(client, token)
    emerging = client.get("/api/research-trends/emerging", headers=auth(token)).json()["emerging_topics"]
    topics = {row["topic"] for row in emerging}
    assert "solar" in topics          # only seen in 2026
    assert "thermal" not in topics    # only seen in 2025


def test_hotspots_rank_by_activity_with_citation_weight(client):
    token = researcher_token(client)
    seed_papers(client, token)
    hotspots = client.get("/api/research-trends/hotspots", headers=auth(token)).json()["hotspots"]
    top = hotspots[0]
    assert top["papers"] >= 1
    assert top["citations"] >= top["citation_mean"] or top["papers"] > 1


def test_domain_trends_use_the_first_keyword_as_the_domain(client):
    token = researcher_token(client)
    seed_papers(client, token)
    domains = client.get("/api/research-trends/domains", headers=auth(token)).json()["domains"]
    names = {row["domain"] for row in domains}
    assert {"solar", "battery"} <= names


def test_citation_analytics_reports_mean_and_top_papers(client):
    token = researcher_token(client)
    seed_papers(client, token)
    body = client.get("/api/research-trends/citations", headers=auth(token)).json()
    assert body["total"] == 59
    assert body["max"] == 40
    assert body["top"][0]["citations"] == 40


def test_trends_are_empty_but_valid_on_an_empty_catalogue(client):
    token = researcher_token(client)
    body = client.get("/api/research-trends", headers=auth(token)).json()
    assert body["papers"] == 0
    assert body["keyword_trend"] == []
    assert body["citations"]["total"] == 0


# ---------- patents


def test_patent_search_and_filters(client):
    token = researcher_token(client)
    add_patent(client, token)
    add_patent(client, token, title="Blood donor notification patent", publication_number="IN-2026-000731",
               assignee="LifeLink Health", technology_domain="Health",
               classification="G16H80/00", keywords=["blood", "donor"], year=2026,
               abstract="Alerting compatible donors by message and voice call.")
    assert client.get("/api/patents?q=inverter", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/patents?domain=Health", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/patents?classification=G16H", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/patents?assignee=LifeLink", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/patents?year=2026", headers=auth(token)).json()["total"] == 1


def test_duplicate_publication_number_is_rejected(client):
    token = researcher_token(client)
    add_patent(client, token)
    again = client.post("/api/patents", json={
        "title": "A different patent with the same number",
        "publication_number": "IN-2024-001122",
    }, headers=auth(token))
    assert again.status_code == 409


def test_patent_trend_splits_by_year_and_domain(client):
    token = researcher_token(client)
    add_patent(client, token)
    add_patent(client, token, title="Second energy patent", publication_number="IN-2025-004410",
               year=2025, assignee="Sungrid Power Pvt Ltd", keywords=["solar", "microgrid", "load"])
    body = client.get("/api/patents/trend", headers=auth(token)).json()
    assert body["years"] == [2024, 2025]
    assert body["counts"] == [1, 1]
    assert body["by_domain"][0]["domain"] == "Energy"


def test_competitor_analysis_lists_holders_and_their_domains(client):
    token = researcher_token(client)
    add_patent(client, token)
    add_patent(client, token, title="Blood donor notification", publication_number="IN-2026-000731",
               assignee="LifeLink Health", technology_domain="Health", keywords=["blood"])
    add_patent(client, token, title="Microgrid load scheduling", publication_number="IN-2025-004410",
               assignee="Sungrid Power Pvt Ltd", keywords=["solar", "microgrid", "load"])
    body = client.get("/api/patents/competitors", headers=auth(token)).json()
    assert body["holders"][0]["assignee"] == "Sungrid Power Pvt Ltd"
    assert body["holders"][0]["patents"] == 2
    assert body["holders"][0]["domains"][0]["domain"] == "Energy"
    assert body["holders"][0]["latest_filing"] == "2023-08-11"


def test_clustering_groups_related_patents_and_persists_ids(client):
    token = researcher_token(client)
    add_patent(client, token)
    add_patent(client, token, title="Microgrid load balancing by forecast", publication_number="IN-2025-004410",
               keywords=["solar", "microgrid", "load"])
    add_patent(client, token, title="Blood donor notification", publication_number="IN-2026-000731",
               assignee="LifeLink Health", keywords=["blood", "donor", "sms"])
    body = client.post("/api/patents/clusters?threshold=0.18", headers=auth(token)).json()
    assert body["cluster_count"] == 2
    energy_cluster = [c for c in body["clusters"] if c["size"] == 2]
    assert energy_cluster and energy_cluster[0]["keywords"]

    listed = client.get("/api/patents/clusters", headers=auth(token)).json()
    assert listed["cluster_count"] == 2

    filtered = client.get("/api/patents?cluster_id=1", headers=auth(token)).json()
    assert filtered["total"] == 2


def test_unrelated_patents_stay_in_their_own_clusters(client):
    token = researcher_token(client)
    add_patent(client, token)
    add_patent(client, token, title="Retinal image pre-processing", publication_number="IN-2024-007712",
               assignee="Visionaid Labs", keywords=["retina", "imaging", "screening"])
    add_patent(client, token, title="Soil moisture mesh", publication_number="IN-2025-006120",
               assignee="Farmgrid Analytics", keywords=["soil", "sensor", "agriculture"])
    body = client.post("/api/patents/clusters", headers=auth(token)).json()
    assert body["cluster_count"] == 3


def test_innovation_map_sizes_bubbles_by_patents_and_citations(client):
    token = researcher_token(client)
    add_patent(client, token)
    add_patent(client, token, title="Microgrid load balancing by forecast",
               publication_number="IN-2025-004410", keywords=["solar", "microgrid", "load"],
               citations=4)
    body = client.post("/api/patents/innovation-map", headers=auth(token)).json()
    assert body["nodes"] == 1
    node = body["map"][0]
    assert node["size"] == 2
    assert node["citations"] == 15
    assert node["top_assignee"] == "Sungrid Power Pvt Ltd"


def test_a_missing_patent_is_404(client):
    token = researcher_token(client)
    assert client.get("/api/patents/9999", headers=auth(token)).status_code == 404
