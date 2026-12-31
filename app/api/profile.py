"""Module 2: research profile, publications and academic history."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user
from app.models import AnalysisRun, Paper, Publication, ResearchProfile, User
from app.schemas import ProfileIn, PublicationIn

router = APIRouter(prefix="/api/profile", tags=["02 research profile"])


def owner(db: Session, user: dict) -> User:
    row = db.query(User).filter(User.email == user["sub"]).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "account no longer exists")
    return row


def profile_dict(row: ResearchProfile) -> dict:
    return {
        "id": row.id, "user_id": row.user_id, "domains": row.domains, "keywords": row.keywords,
        "technology_areas": row.technology_areas, "organization": row.organization,
        "department": row.department, "orcid": row.orcid,
        "years_experience": row.years_experience, "website": row.website,
        "updated_at": row.updated_at.isoformat(),
    }


def publication_dict(row: Publication) -> dict:
    return {
        "id": row.id, "title": row.title, "venue": row.venue, "year": row.year,
        "doi": row.doi, "authors": row.authors, "citations": row.citations,
        "status": row.status,
    }


@router.get("")
def get_profile(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = owner(db, user)
    row = db.query(ResearchProfile).filter(ResearchProfile.user_id == me.id).first()
    if not row:
        # a brand new account gets an empty profile rather than a 404
        row = ResearchProfile(user_id=me.id, domains=[], keywords=[], technology_areas=[])
        db.add(row)
        db.commit()
    return {"profile": profile_dict(row), "complete": bool(row.domains and row.keywords)}


@router.put("")
def save_profile(payload: ProfileIn, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = owner(db, user)
    row = db.query(ResearchProfile).filter(ResearchProfile.user_id == me.id).first()
    if not row:
        row = ResearchProfile(user_id=me.id)
        db.add(row)
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    db.commit()
    return {"profile": profile_dict(row), "complete": bool(row.domains and row.keywords)}


@router.get("/completeness")
def completeness(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """How much of the profile is filled in, and what is missing."""
    me = owner(db, user)
    row = db.query(ResearchProfile).filter(ResearchProfile.user_id == me.id).first()
    fields = {
        "domains": bool(row and row.domains),
        "keywords": bool(row and row.keywords),
        "technology_areas": bool(row and row.technology_areas),
        "organization": bool(row and row.organization),
        "years_experience": bool(row and row.years_experience is not None),
    }
    missing = [name for name, filled in fields.items() if not filled]
    percent = round(100 * (len(fields) - len(missing)) / len(fields))
    return {"percent": percent, "fields": fields, "missing": missing}


@router.get("/publications")
def list_publications(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = owner(db, user)
    rows = db.query(Publication).filter(Publication.user_id == me.id).order_by(
        Publication.year.desc(), Publication.id.desc()
    ).all()
    return {"total": len(rows), "publications": [publication_dict(r) for r in rows]}


@router.post("/publications", status_code=201)
def add_publication(payload: PublicationIn, user: dict = Depends(current_user),
                    db: Session = Depends(get_db)):
    me = owner(db, user)
    if payload.doi and db.query(Publication).filter(
        Publication.user_id == me.id, Publication.doi == payload.doi
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "that DOI is already in your publication list")
    row = Publication(user_id=me.id, **payload.model_dump())
    db.add(row)
    db.commit()
    return {"publication": publication_dict(row)}


@router.delete("/publications/{publication_id}", status_code=204)
def delete_publication(publication_id: int, user: dict = Depends(current_user),
                       db: Session = Depends(get_db)):
    me = owner(db, user)
    row = db.get(Publication, publication_id)
    if not row or row.user_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "publication not found")
    db.delete(row)
    db.commit()
    return None


@router.get("/history")
def research_history(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Academic history: publications by year plus every analysis the user ran."""
    me = owner(db, user)
    rows = db.query(Publication).filter(Publication.user_id == me.id).all()
    by_year: dict = {}
    for row in rows:
        key = str(row.year or "undated")
        by_year[key] = by_year.get(key, 0) + 1
    runs = db.query(AnalysisRun).order_by(AnalysisRun.id.desc()).limit(50).all()
    return {
        "publications_by_year": by_year,
        "publication_count": len(rows),
        "citation_total": sum(r.citations or 0 for r in rows),
        "runs": [
            {"id": r.id, "kind": r.kind, "result_summary": r.result_summary,
             "created_at": r.created_at.isoformat()}
            for r in runs
        ],
    }


@router.get("/suggest-keywords")
def suggest_keywords(limit: int = Query(default=10, ge=1, le=30),
                     user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Keywords from the paper catalogue that match your stated domains."""
    me = owner(db, user)
    row = db.query(ResearchProfile).filter(ResearchProfile.user_id == me.id).first()
    domains = {d.lower() for d in (row.domains if row else [])}
    counts: dict = {}
    for paper in db.query(Paper).all():
        for word in (paper.keywords or []):
            key = word.lower()
            weight = 2 if key in domains else 1
            counts[key] = counts.get(key, 0) + weight
    rows = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return {"suggestions": [{"keyword": k, "score": v} for k, v in rows]}
