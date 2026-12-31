"""Demo dataset so a fresh install has something to analyse.

Run automatically on first start (SEED_ON_START=1, the default) or by hand:

    python -m app.seed
"""

import json
import pathlib

from app.core.database import SessionLocal
from app.models import Grant, Paper, Patent, Technology

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "docs" / "data"


def load(name: str) -> list:
    path = DATA_DIR / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def seed_if_empty() -> dict:
    db = SessionLocal()
    try:
        if db.query(Paper).count() or db.query(Grant).count() or db.query(Patent).count():
            return {"seeded": False}

        papers = load("papers.json")
        for row in papers:
            db.add(Paper(**row))

        grants = load("grants.json")
        for row in grants:
            db.add(Grant(**row))

        patents = load("patents.json")
        for row in patents:
            db.add(Patent(**row))

        technologies = load("technologies.json")
        for row in technologies:
            db.add(Technology(**row))

        db.commit()
        return {"seeded": True, "papers": len(papers), "grants": len(grants),
                "patents": len(patents), "technologies": len(technologies)}
    finally:
        db.close()


if __name__ == "__main__":
    print(seed_if_empty())
