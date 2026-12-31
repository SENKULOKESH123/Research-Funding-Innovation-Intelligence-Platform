"""Module 2: research profile, publications and academic history."""

from tests.conftest import add_paper, auth, make_profile, register, researcher_token


def test_a_new_account_gets_an_empty_profile_not_a_404(client):
    token = researcher_token(client)
    body = client.get("/api/profile", headers=auth(token)).json()
    assert body["profile"]["domains"] == []
    assert body["complete"] is False


def test_profile_can_be_saved_and_read_back(client):
    token = researcher_token(client)
    make_profile(client, token, domains=["energy", "health"], keywords=["solar", "blood"])
    body = client.get("/api/profile", headers=auth(token)).json()
    assert body["profile"]["domains"] == ["energy", "health"]
    assert body["profile"]["keywords"] == ["solar", "blood"]
    assert body["complete"] is True


def test_profile_save_is_an_upsert_not_a_second_row(client):
    token = researcher_token(client)
    make_profile(client, token)
    updated = client.put("/api/profile", json={
        "domains": ["policy"], "keywords": ["funding"], "organization": "ICFAI",
    }, headers=auth(token)).json()
    assert updated["profile"]["domains"] == ["policy"]


def test_profile_completeness_lists_what_is_missing(client):
    token = researcher_token(client)
    empty = client.get("/api/profile/completeness", headers=auth(token)).json()
    assert empty["percent"] == 0
    assert "domains" in empty["missing"]

    client.put("/api/profile", json={"domains": ["energy"], "keywords": ["solar"],
                                     "technology_areas": ["power"],
                                     "organization": "ICFAI", "years_experience": 1},
               headers=auth(token))
    full = client.get("/api/profile/completeness", headers=auth(token)).json()
    assert full["percent"] == 100
    assert full["missing"] == []


def test_years_of_experience_has_a_sane_range(client):
    token = researcher_token(client)
    assert client.put("/api/profile", json={"domains": [], "keywords": [],
                                            "years_experience": 200},
                      headers=auth(token)).status_code == 422


def test_publications_can_be_added_listed_and_deleted(client):
    token = researcher_token(client)
    created = client.post("/api/profile/publications", json={
        "title": "Explainable grant matching", "venue": "SciTech Policy Review",
        "year": 2026, "doi": "10.1000/policy.2026.004", "citations": 2,
    }, headers=auth(token))
    assert created.status_code == 201
    publication_id = created.json()["publication"]["id"]

    listed = client.get("/api/profile/publications", headers=auth(token)).json()
    assert listed["total"] == 1

    assert client.delete("/api/profile/publications/%d" % publication_id,
                         headers=auth(token)).status_code == 204
    assert client.get("/api/profile/publications", headers=auth(token)).json()["total"] == 0


def test_the_same_doi_cannot_be_added_twice(client):
    token = researcher_token(client)
    payload = {"title": "First title", "doi": "10.1000/dup.1"}
    client.post("/api/profile/publications", json=payload, headers=auth(token))
    payload["title"] = "Different title, same DOI"
    assert client.post("/api/profile/publications", json=payload,
                       headers=auth(token)).status_code == 409


def test_publications_are_private_to_their_owner(client):
    first = researcher_token(client, "first@example.test")
    second = register(client, "second@example.test")["token"]
    publication_id = client.post("/api/profile/publications", json={"title": "Mine only"},
                                 headers=auth(first)).json()["publication"]["id"]
    assert client.get("/api/profile/publications", headers=auth(second)).json()["total"] == 0
    assert client.delete("/api/profile/publications/%d" % publication_id,
                         headers=auth(second)).status_code == 404


def test_research_history_counts_publications_by_year(client):
    token = researcher_token(client)
    client.post("/api/profile/publications", json={"title": "One", "year": 2026}, headers=auth(token))
    client.post("/api/profile/publications", json={"title": "Two", "year": 2026}, headers=auth(token))
    client.post("/api/profile/publications", json={"title": "Three", "year": 2025}, headers=auth(token))
    history = client.get("/api/profile/history", headers=auth(token)).json()
    assert history["publication_count"] == 3
    assert history["publications_by_year"]["2026"] == 2
    assert history["publications_by_year"]["2025"] == 1


def test_keyword_suggestions_prefer_the_stated_domains(client):
    admin = researcher_token(client)
    add_paper(client, admin, keywords=["solar", "microgrid"])
    add_paper(client, admin, title="Blood donors over SMS", doi="10.1000/blood.1",
              keywords=["blood", "donor"])
    make_profile(client, admin, domains=["blood"], keywords=["donor"])
    body = client.get("/api/profile/suggest-keywords", headers=auth(admin)).json()
    tokens = [row["keyword"] for row in body["suggestions"]]
    assert tokens[0] in {"blood", "donor"}
    assert "solar" in tokens
