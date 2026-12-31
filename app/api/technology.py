"""Module 6: technology intelligence endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user, require_role
from app.models import Grant, Paper, Patent, Technology
from app.schemas import TechnologyIn
from app.services import technology as service

router = APIRouter(prefix="/api/technologies", tags=["06 technology intelligence"])


def tech_dict(row: Technology) -> dict:
    return {
        "id": row.id, "name": row.name, "domain": row.domain, "description": row.description,
        "maturity_stage": row.maturity_stage, "adoption_score": row.adoption_score,
        "growth_score": row.growth_score, "keywords": row.keywords,
    }


@router.post("", status_code=201,
             dependencies=[Depends(require_role("researcher", "innovation_manager", "admin"))])
def create_technology(payload: TechnologyIn, db: Session = Depends(get_db)):
    if db.query(Technology).filter(Technology.name == payload.name).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "that technology already exists")
    row = Technology(**payload.model_dump())
    db.add(row)
    db.commit()
    return {"technology": tech_dict(row)}


@router.get("")
def list_technologies(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Technology).order_by(Technology.name).all()
    return {"total": len(rows), "technologies": [tech_dict(r) for r in rows]}


@router.get("/emerging")
def emerging(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return {"emerging": service.emerging_technologies(
        db.query(Paper).all(), db.query(Patent).all()
    )}


@router.get("/opportunities")
def opportunities(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return {"opportunities": service.opportunity_radar(
        db.query(Paper).all(), db.query(Patent).all(), db.query(Grant).all()
    )}


@router.get("/{name}")
def technology_detail(name: str, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Maturity, adoption, growth and competitive signals for one technology."""
    stored = db.query(Technology).filter(Technology.name == name).first()
    keywords = [name] + ([k for k in (stored.keywords or [])] if stored else [])
    overview = service.technology_overview(
        name, db.query(Paper).all(), db.query(Patent).all(), keywords
    )
    if stored:
        overview["stored"] = tech_dict(stored)
    return overview
