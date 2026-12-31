"""Modules 9, 10 and 11: dashboards, notifications and reports."""

from tests.conftest import (
    admin_token, add_grant, add_paper, add_patent, auth, make_profile, register,
    researcher_token,
)


def seed_everything(client, token):
    add_paper(client, token)
    add_paper(client, token, title="Blood donors over SMS", doi="10.1000/blood.1",
              keywords=["blood", "donor", "sms"], trl=9, citations=9)
    add_grant(client, token)
    add_patent(client, token)
    make_profile(client, token)


# ---------- dashboards


def test_dashboard_returns_counts_trend_and_top_grants(client):
    token = researcher_token(client)
    seed_everything(client, token)
    body = client.get("/api/dashboard", headers=auth(token)).json()
    assert body["counts"]["papers"] == 2
    assert body["counts"]["grants"] == 1
    assert body["counts"]["patents"] == 1
    assert body["counts"]["users"] >= 2
    assert body["trend"]["years"] == [2026]
    assert body["top_grants"][0]["title"] == "Solar Microgrid Demonstration Grants"
    assert "solar" in body["themes"]


def test_every_dashboard_requires_a_token(client):
    for path in ("/api/dashboard", "/api/dashboard/researcher", "/api/dashboard/startup",
                 "/api/dashboard/innovation-manager", "/api/dashboard/admin"):
        assert client.get(path).status_code == 401, path


def test_researcher_dashboard_is_built_from_the_users_profile(client):
    token = researcher_token(client)
    seed_everything(client, token)
    body = client.get("/api/dashboard/researcher", headers=auth(token)).json()
    assert body["profile_complete"] is True
    assert body["themes"]
    assert body["funding_recommendations"][0]["title"] == "Solar Microgrid Demonstration Grants"
    assert body["publication_analytics"]["total"] == 0
    assert body["patent_insights"]["total"] == 1
    assert body["innovation_scores"][0]["score"] > 0


def test_startup_dashboard_offers_opportunities_and_routes(client):
    token = researcher_token(client)
    seed_everything(client, token)
    body = client.get("/api/dashboard/startup", headers=auth(token)).json()
    assert body["funding_opportunities"]
    assert body["technology_opportunities"]
    assert body["patent_intelligence"]["total"] == 1
    assert body["commercialization"][0]["route"]


def test_innovation_manager_dashboard_aggregates_the_portfolio(client):
    token = researcher_token(client)
    seed_everything(client, token)
    body = client.get("/api/dashboard/innovation-manager", headers=auth(token)).json()
    assert body["portfolio"]["items"] == 2
    assert body["portfolio"]["mean_score"] > 0
    assert body["pipeline"]["trl_distribution"]["papers"] == 2
    assert body["funding_analytics"]["calls"] == 1
    assert body["funding_analytics"]["total_amount_inr"] == 2_500_000


def test_admin_dashboard_is_admin_only_and_counts_users(client):
    researcher = researcher_token(client)
    assert client.get("/api/dashboard/admin", headers=auth(researcher)).status_code == 403
    admin = client.post("/api/auth/login", json={
        "email": "admin@example.test", "password": "a-long-test-password",
    }).json()["token"]
    seed_everything(client, researcher)
    body = client.get("/api/dashboard/admin", headers=auth(admin)).json()
    assert body["users"]["total"] == 2
    assert body["users"]["active"] == 2
    assert body["platform_analytics"]["papers"] == 2
    assert len(body["reports"]["available"]) == 5


def test_audit_log_records_registration_and_login(client):
    researcher_token(client)
    admin = client.post("/api/auth/login", json={
        "email": "admin@example.test", "password": "a-long-test-password",
    }).json()["token"]
    body = client.get("/api/dashboard/audit", headers=auth(admin)).json()
    actions = {entry["action"] for entry in body["audit"]}
    assert {"register", "login"} <= actions


# ---------- notifications


def test_a_subscription_can_be_created_listed_and_deleted(client):
    token = researcher_token(client)
    created = client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Solar calls", "keywords": ["solar"],
    }, headers=auth(token))
    assert created.status_code == 201
    subscription_id = created.json()["subscription"]["id"]
    assert client.get("/api/notifications/subscriptions",
                      headers=auth(token)).json()["total"] == 1
    assert client.delete("/api/notifications/subscriptions/%d" % subscription_id,
                         headers=auth(token)).status_code == 204


def test_an_unknown_alert_kind_is_rejected(client):
    token = researcher_token(client)
    response = client.post("/api/notifications/subscriptions", json={
        "kind": "gossip", "label": "Everything",
    }, headers=auth(token))
    assert response.status_code == 422


def test_running_alerts_raises_a_funding_notification(client):
    token = researcher_token(client)
    add_grant(client, token)
    client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Solar calls", "keywords": ["solar"],
    }, headers=auth(token))
    body = client.post("/api/notifications/run", headers=auth(token)).json()
    assert body["subscriptions"] == 1
    assert body["created"] == 1
    listed = client.get("/api/notifications", headers=auth(token)).json()
    assert listed["total"] == 1
    assert listed["unread"] == 1
    assert "Score" in listed["notifications"][0]["body"]


def test_running_alerts_twice_does_not_duplicate(client):
    token = researcher_token(client)
    add_grant(client, token)
    client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Solar calls", "keywords": ["solar"],
    }, headers=auth(token))
    client.post("/api/notifications/run", headers=auth(token))
    second = client.post("/api/notifications/run", headers=auth(token)).json()
    assert second["created"] == 0
    assert client.get("/api/notifications", headers=auth(token)).json()["total"] == 1


def test_patent_technology_and_trend_alerts_each_fire(client):
    token = researcher_token(client)
    add_paper(client, token, trl=7)
    add_patent(client, token)
    client.post("/api/technologies", json={"name": "Solar microgrid", "keywords": ["solar"],
                                           "maturity_stage": "pilot", "adoption_score": 62},
                headers=auth(token))
    for kind in ("patent", "technology", "trend"):
        client.post("/api/notifications/subscriptions", json={
            "kind": kind, "label": kind, "keywords": ["solar"],
        }, headers=auth(token))
    body = client.post("/api/notifications/run", headers=auth(token)).json()
    kinds = {row["kind"] for row in body["notifications"]}
    assert {"patent", "technology", "trend"} <= kinds


def test_a_closed_deadline_does_not_raise_a_funding_alert(client):
    token = researcher_token(client)
    add_grant(client, token, deadline="2019-01-01")
    client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Old calls", "keywords": ["solar"],
    }, headers=auth(token))
    assert client.post("/api/notifications/run", headers=auth(token)).json()["created"] == 0


def test_a_single_notification_can_be_marked_read(client):
    token = researcher_token(client)
    add_grant(client, token)
    client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Solar calls", "keywords": ["solar"],
    }, headers=auth(token))
    client.post("/api/notifications/run", headers=auth(token))
    notification = client.get("/api/notifications", headers=auth(token)).json()["notifications"][0]
    updated = client.post("/api/notifications/%d/read" % notification["id"],
                          headers=auth(token)).json()["notification"]
    assert updated["is_read"] is True
    assert client.get("/api/notifications?unread_only=true",
                      headers=auth(token)).json()["total"] == 0


def test_read_all_clears_every_unread_notification(client):
    token = researcher_token(client)
    add_grant(client, token)
    add_patent(client, token)
    client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Solar calls", "keywords": ["solar"],
    }, headers=auth(token))
    client.post("/api/notifications/subscriptions", json={
        "kind": "patent", "label": "Solar patents", "keywords": ["solar"],
    }, headers=auth(token))
    client.post("/api/notifications/run", headers=auth(token))
    assert client.get("/api/notifications", headers=auth(token)).json()["unread"] == 2
    marked = client.post("/api/notifications/read-all", headers=auth(token)).json()
    assert marked["marked"] == 2
    assert client.get("/api/notifications?unread_only=true",
                      headers=auth(token)).json()["total"] == 0


def test_notifications_are_private_to_their_owner(client):
    first = researcher_token(client, "first@example.test")
    second = register(client, "second@example.test")["token"]
    add_grant(client, first)
    client.post("/api/notifications/subscriptions", json={
        "kind": "funding", "label": "Solar calls", "keywords": ["solar"],
    }, headers=auth(first))
    client.post("/api/notifications/run", headers=auth(first))
    notification = client.get("/api/notifications", headers=auth(first)).json()["notifications"][0]
    assert client.get("/api/notifications", headers=auth(second)).json()["total"] == 0
    assert client.post("/api/notifications/%d/read" % notification["id"],
                       headers=auth(second)).status_code == 404


# ---------- reports


def test_report_preview_is_json_with_sections(client):
    token = researcher_token(client)
    seed_everything(client, token)
    body = client.get("/api/reports?kind=innovation_intelligence", headers=auth(token)).json()
    assert body["kind"] == "innovation_intelligence"
    headings = {section["heading"] for section in body["sections"]}
    assert "Platform summary" in headings
    assert "Funding opportunities" in headings
    assert "Patent landscape" in headings


def test_each_report_kind_only_includes_its_own_sections(client):
    token = researcher_token(client)
    seed_everything(client, token)
    funding = client.get("/api/reports?kind=funding", headers=auth(token)).json()
    headings = {s["heading"] for s in funding["sections"]}
    assert headings == {"Funding opportunities"}
    trend = client.get("/api/reports?kind=research_trend", headers=auth(token)).json()
    assert {s["heading"] for s in trend["sections"]} == {"Research trend", "Growth keywords"}


def test_pdf_export_returns_a_pdf_file(client):
    token = researcher_token(client)
    seed_everything(client, token)
    response = client.get("/api/reports/funding?format=pdf", headers=auth(token))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:4] == b"%PDF"
    assert "funding.pdf" in response.headers["content-disposition"]


def test_excel_export_returns_a_workbook(client):
    token = researcher_token(client)
    seed_everything(client, token)
    response = client.get("/api/reports/patent?format=excel", headers=auth(token))
    assert response.status_code == 200
    assert response.content[:2] == b"PK"
    assert "patent.xlsx" in response.headers["content-disposition"]


def test_json_export_carries_the_report_body(client):
    token = researcher_token(client)
    seed_everything(client, token)
    response = client.post("/api/reports/generate", json={
        "kind": "commercialization", "format": "json",
    }, headers=auth(token))
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "commercialization"
    assert body["sections"][0]["heading"] == "Commercialization recommendations"


def test_an_unknown_report_kind_or_format_is_rejected(client):
    token = researcher_token(client)
    assert client.get("/api/reports?kind=gossip", headers=auth(token)).status_code == 422
    assert client.get("/api/reports/funding?format=docx", headers=auth(token)).status_code == 422


def test_reports_require_authentication(client):
    assert client.get("/api/reports?kind=funding").status_code == 401
