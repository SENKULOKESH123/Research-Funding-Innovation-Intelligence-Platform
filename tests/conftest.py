"""Test setup: one throwaway SQLite database per test and helper clients."""

import os

os.environ["DATABASE_URL"] = "sqlite:///./tests/test_platform.db"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["SEED_ON_START"] = "0"

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine
from app.main import create_app

ADMIN_EMAIL = "admin@example.test"
PASSWORD = "a-long-test-password"


@pytest.fixture(scope="session")
def app():
    return create_app()


@pytest.fixture()
def client(app):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestClient(app)


def register(client, email="researcher@example.test", full_name="Senku Lokesh"):
    response = client.post("/api/auth/register", json={
        "email": email,
        "full_name": full_name,
        "password": PASSWORD,
        "institution": "ICFAI University Raipur",
    })
    assert response.status_code == 201, response.text
    return response.json()


def admin_token(client):
    """The first account registered on a fresh database becomes the administrator."""
    return register(client, ADMIN_EMAIL, "Platform Admin")["token"]


def researcher_token(client, email="researcher@example.test"):
    admin_token(client)
    return register(client, email, "Senku Lokesh")["token"]


def auth(token):
    return {"Authorization": "Bearer " + token}


def make_profile(client, token, domains=None, keywords=None):
    payload = {
        "domains": domains or ["energy"],
        "keywords": keywords or ["solar", "microgrid"],
        "technology_areas": ["power electronics"],
        "organization": "ICFAI University Raipur",
        "years_experience": 2,
    }
    response = client.put("/api/profile", json=payload, headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def add_paper(client, token, **overrides):
    payload = {
        "title": "Solar microgrid load balancing with a deployed controller",
        "abstract": "We report a field trial of a prototype microgrid controller. "
                    "Peak load fell by 18 percent. Costs rose by four percent.",
        "authors": ["S Lokesh"],
        "year": 2026,
        "venue": "IEEE Energy Conference",
        "doi": "10.1000/energy.2026.001",
        "keywords": ["solar", "microgrid", "load-balancing"],
        "trl": 7,
        "citations": 14,
    }
    payload.update(overrides)
    response = client.post("/api/papers", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()["paper"]


def add_grant(client, token, **overrides):
    payload = {
        "title": "Solar Microgrid Demonstration Grants",
        "funder": "Department of Science and Technology",
        "funder_type": "government",
        "country": "India",
        "amount_inr": 2_500_000,
        "deadline": "2027-03-31",
        "eligibility": "Indian institutions with a prototype.",
        "themes": ["solar", "microgrid"],
        "url": "https://dst.gov.in/",
    }
    payload.update(overrides)
    response = client.post("/api/funding", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()["grant"]


def add_patent(client, token, **overrides):
    payload = {
        "title": "Microgrid inverter control with adaptive load shedding",
        "assignee": "Sungrid Power Pvt Ltd",
        "publication_number": "IN-2024-001122",
        "year": 2024,
        "filing_date": "2023-08-11",
        "classification": "H02J3/38",
        "technology_domain": "Energy",
        "abstract": "An inverter controller that sheds non critical load.",
        "keywords": ["solar", "microgrid", "inverter"],
        "citations": 11,
    }
    payload.update(overrides)
    response = client.post("/api/patents", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()["patent"]
