"""Module 1: registration, tokens, roles and account administration."""

from tests.conftest import ADMIN_EMAIL, PASSWORD, admin_token, auth, register, researcher_token


def test_first_account_becomes_the_administrator(client):
    body = register(client)
    assert body["role"] == "admin"
    assert client.get("/api/auth/me", headers=auth(body["token"])).json()["role"] == "admin"


def test_later_accounts_start_as_researchers(client):
    admin_token(client)
    assert register(client, "second@example.test")["role"] == "researcher"


def test_registration_returns_a_three_part_token(client):
    body = register(client)
    assert body["token"].count(".") == 2


def test_role_cannot_be_taken_from_the_request_body(client):
    response = client.post("/api/auth/register", json={
        "email": "sneaky@example.test", "full_name": "Sneaky User",
        "password": PASSWORD, "role": "admin",
    })
    assert response.status_code == 201
    assert response.json()["role"] == "admin"  # first ever account
    second = client.post("/api/auth/register", json={
        "email": "sneaky2@example.test", "full_name": "Sneaky Two",
        "password": PASSWORD, "role": "admin",
    })
    assert second.json()["role"] == "researcher"


def test_duplicate_email_is_rejected(client):
    register(client)
    again = client.post("/api/auth/register", json={
        "email": "researcher@example.test", "full_name": "Someone Else", "password": PASSWORD,
    })
    assert again.status_code == 409


def test_email_is_normalised_to_lowercase(client):
    response = client.post("/api/auth/register", json={
        "email": "  Mixed.Case@Example.TEST ", "full_name": "Mixed Case", "password": PASSWORD,
    })
    assert response.json()["email"] == "mixed.case@example.test"


def test_short_password_is_rejected(client):
    response = client.post("/api/auth/register", json={
        "email": "x@example.test", "full_name": "Short", "password": "short",
    })
    assert response.status_code == 422


def test_invalid_email_is_rejected(client):
    response = client.post("/api/auth/register", json={
        "email": "not-an-email", "full_name": "Bad Email", "password": PASSWORD,
    })
    assert response.status_code == 422


def test_login_returns_a_working_token(client):
    register(client)
    response = client.post("/api/auth/login", json={
        "email": "researcher@example.test", "password": PASSWORD,
    })
    assert response.status_code == 200
    assert client.get("/api/auth/me", headers=auth(response.json()["token"])).status_code == 200


def test_login_with_wrong_password_fails(client):
    register(client)
    response = client.post("/api/auth/login", json={
        "email": "researcher@example.test", "password": "wrong-password-entirely",
    })
    assert response.status_code == 401


def test_protected_route_without_a_token_is_401(client):
    assert client.get("/api/profile").status_code == 401


def test_tampered_token_is_rejected(client):
    token = register(client)["token"]
    header, payload, signature = token.split(".")
    tampered = "%s.%s.%s" % (header, payload, signature[:-3] + "abc")
    assert client.get("/api/profile", headers=auth(tampered)).status_code == 401


def test_garbage_token_is_rejected(client):
    assert client.get("/api/profile", headers=auth("not-a-token")).status_code == 401


def test_user_listing_is_admin_only(client):
    token = researcher_token(client)
    assert client.get("/api/auth/users", headers=auth(token)).status_code == 403


def test_admin_can_list_users(client):
    admin = admin_token(client)
    register(client, "second@example.test")
    body = client.get("/api/auth/users", headers=auth(admin)).json()
    assert body["total"] == 2
    assert {u["email"] for u in body["users"]} == {ADMIN_EMAIL, "second@example.test"}


def test_admin_can_change_a_role_and_invalid_roles_are_rejected(client):
    admin = admin_token(client)
    second = register(client, "second@example.test")
    changed = client.patch("/api/auth/users/%d/role" % second["id"],
                           json={"role": "innovation_manager"}, headers=auth(admin))
    assert changed.status_code == 200
    assert changed.json()["user"]["role"] == "innovation_manager"
    bad = client.patch("/api/auth/users/%d/role" % second["id"],
                       json={"role": "wizard"}, headers=auth(admin))
    assert bad.status_code == 422


def test_the_last_administrator_cannot_be_demoted(client):
    admin = admin_token(client)
    me = client.get("/api/auth/me", headers=auth(admin)).json()
    response = client.patch("/api/auth/users/%d/role" % me["id"],
                            json={"role": "researcher"}, headers=auth(admin))
    assert response.status_code == 409


def test_admin_cannot_deactivate_themselves(client):
    admin = admin_token(client)
    me = client.get("/api/auth/me", headers=auth(admin)).json()
    assert client.patch("/api/auth/users/%d/deactivate" % me["id"],
                        headers=auth(admin)).status_code == 409


def test_a_deactivated_account_can_no_longer_log_in(client):
    admin = admin_token(client)
    second = register(client, "second@example.test")
    client.patch("/api/auth/users/%d/deactivate" % second["id"], headers=auth(admin))
    login = client.post("/api/auth/login", json={"email": "second@example.test", "password": PASSWORD})
    assert login.status_code == 403


def test_password_reset_does_not_reveal_whether_an_account_exists(client):
    register(client)
    known = client.post("/api/auth/password-reset-link", json={"email": "researcher@example.test"})
    unknown = client.post("/api/auth/password-reset-link", json={"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 200
    assert known.json()["sent"] is True and unknown.json()["sent"] is True
    assert "token" not in unknown.json()


def test_health_reports_every_module(client):
    body = client.get("/api/health").json()
    assert body["modules"] == 12
    assert "auth" in body["module_names"]
    assert "reports" in body["module_names"]


def test_unknown_route_is_404(client):
    assert client.get("/api/does-not-exist").status_code == 404
