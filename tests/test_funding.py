"""Module 3: funding discovery, search, matching and comparison."""

from tests.conftest import add_grant, auth, make_profile, register, researcher_token


def test_a_grant_can_be_created_and_fetched(client):
    token = researcher_token(client)
    grant = add_grant(client, token)
    fetched = client.get("/api/funding/%d" % grant["id"], headers=auth(token)).json()["grant"]
    assert fetched["funder"] == "Department of Science and Technology"
    assert fetched["themes"] == ["solar", "microgrid"]


def test_creating_a_grant_for_a_missing_paper_is_404(client):
    token = researcher_token(client)
    response = client.post("/api/funding", json={
        "title": "Call tied to nothing", "funder": "DST", "paper_id": 9999,
    }, headers=auth(token))
    assert response.status_code == 404


def test_search_matches_title_funder_and_eligibility(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_grant(client, token, title="Digital Health Challenge", funder="National Health Board",
              themes=["blood"], eligibility="Teams with a deployed health system.")
    assert client.get("/api/funding?q=microgrid", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/funding?q=health", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/funding?q=nothing", headers=auth(token)).json()["total"] == 0


def test_filters_by_funder_type_country_and_amount(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_grant(client, token, title="Seed grants for screening", funder="Global Research Council",
              funder_type="international", country="Global", amount_inr=3_000_000,
              themes=["imaging"])
    assert client.get("/api/funding?funder_type=international",
                      headers=auth(token)).json()["total"] == 1
    assert client.get("/api/funding?country=India", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/funding?min_amount=2800000", headers=auth(token)).json()["total"] == 1
    assert client.get("/api/funding?theme=imaging", headers=auth(token)).json()["total"] == 1


def test_funder_breakdown_totals_the_money(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_grant(client, token, title="Second call under the same funder", amount_inr=1_000_000)
    body = client.get("/api/funding/funders", headers=auth(token)).json()
    assert body["total"] == 1
    assert body["funders"][0]["calls"] == 2
    assert body["funders"][0]["amount_inr"] == 3_500_000


def test_structured_search_filters_on_the_body(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_grant(client, token, title="Health challenge", country="Global", themes=["blood"],
              funder="National Health Board", amount_inr=900_000)
    body = client.post("/api/funding/search", json={
        "themes": ["blood"], "min_amount": 500_000,
    }, headers=auth(token)).json()
    assert body["total"] == 1
    assert body["grants"][0]["title"] == "Health challenge"


def test_structured_search_with_open_only_drops_closed_calls(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_grant(client, token, title="Closed call", deadline="2020-01-01")
    body = client.post("/api/funding/search", json={"open_only": True}, headers=auth(token)).json()
    assert body["total"] == 1
    assert body["grants"][0]["title"] == "Solar Microgrid Demonstration Grants"


def test_matching_scores_theme_overlap_and_explains_itself(client):
    token = researcher_token(client)
    add_grant(client, token)
    body = client.post("/api/funding/match", json={"themes": ["solar", "microgrid"]},
                       headers=auth(token)).json()
    match = body["matches"][0]
    assert match["overlap"] == ["microgrid", "solar"]
    assert any("matches themes" in reason for reason in match["reasons"])
    assert match["score"] > 0


def test_a_grant_with_no_overlap_scores_low_and_says_so(client):
    token = researcher_token(client)
    add_grant(client, token)
    body = client.post("/api/funding/match", json={"themes": ["poetry"]}, headers=auth(token)).json()
    assert body["matches"][0]["reasons"][0] == "no theme overlap"


def test_recommendations_use_the_callers_own_profile(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_grant(client, token, title="Poetry fellowship", funder="Arts Council",
              themes=["poetry"], amount_inr=100_000)
    make_profile(client, token, domains=["energy"], keywords=["solar", "microgrid"])
    body = client.get("/api/funding/recommendations", headers=auth(token)).json()
    assert body["themes_used"] == ["energy", "microgrid", "solar"]
    assert body["matches"][0]["title"] == "Solar Microgrid Demonstration Grants"


def test_comparison_orders_by_score(client):
    token = researcher_token(client)
    strong = add_grant(client, token)
    weak = add_grant(client, token, title="Poetry fellowship", funder="Arts Council",
                     themes=["poetry"], amount_inr=50_000)
    body = client.post("/api/funding/compare", json={
        "grant_ids": [weak["id"], strong["id"]], "themes": ["solar", "microgrid"],
    }, headers=auth(token)).json()
    assert body["comparison"][0]["grant_id"] == strong["id"]
    assert body["comparison"][0]["score"] > body["comparison"][1]["score"]


def test_comparison_rejects_an_empty_list_and_a_missing_grant(client):
    token = researcher_token(client)
    assert client.post("/api/funding/compare", json={"grant_ids": []},
                       headers=auth(token)).status_code == 422
    assert client.post("/api/funding/compare", json={"grant_ids": [4321]},
                       headers=auth(token)).status_code == 404


def test_saved_searches_are_private_and_named_uniquely(client):
    first = researcher_token(client, "first@example.test")
    second = register(client, "second@example.test")["token"]
    created = client.post("/api/funding/save", json={"name": "Solar grants",
                                                     "query": {"themes": ["solar"]}},
                          headers=auth(first))
    assert created.status_code == 201
    assert client.post("/api/funding/save", json={"name": "Solar grants", "query": {}},
                       headers=auth(first)).status_code == 409
    assert client.get("/api/funding/saved", headers=auth(second)).json()["saved_searches"] == []


def test_deleting_a_grant_is_admin_only(client):
    token = researcher_token(client, "researcher@example.test")
    grant = add_grant(client, token)
    assert client.delete("/api/funding/%d" % grant["id"], headers=auth(token)).status_code == 403
    admin = client.post("/api/auth/login", json={
        "email": "admin@example.test", "password": "a-long-test-password",
    }).json()["token"]
    assert client.delete("/api/funding/%d" % grant["id"], headers=auth(admin)).status_code == 204
