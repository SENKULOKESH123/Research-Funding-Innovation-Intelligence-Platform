"""Module 4: research trend intelligence endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user
from app.models import Paper
from app.services import trends as service

router = APIRouter(prefix="/api/research-trends", tags=["04 research trends"])


@router.get("")
def overview(limit: int = Query(default=10, ge=1, le=50), user: dict = Depends(current_user),
             db: Session = Depends(get_db)):
    papers = db.query(Paper).all()
    return {
        "papers": len(papers),
        "publication_trend": service.papers_per_year(papers),
        "keyword_trend": service.keyword_trend(papers, limit),
        "emerging_topics": service.emerging_topics(papers),
        "hotspots": service.hotspots(papers),
        "domains": service.domain_trends(papers),
        "citations": service.citation_analytics(papers),
    }


@router.get("/emerging")
def emerging(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return {"emerging_topics": service.emerging_topics(db.query(Paper).all())}


@router.get("/hotspots")
def hotspots(limit: int = Query(default=5, ge=1, le=25), user: dict = Depends(current_user),
             db: Session = Depends(get_db)):
    return {"hotspots": service.hotspots(db.query(Paper).all(), limit)}


@router.get("/domains")
def domains(limit: int = Query(default=6, ge=1, le=25), user: dict = Depends(current_user),
            db: Session = Depends(get_db)):
    return {"domains": service.domain_trends(db.query(Paper).all(), limit)}


@router.get("/citations")
def citations(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return service.citation_analytics(db.query(Paper).all())
