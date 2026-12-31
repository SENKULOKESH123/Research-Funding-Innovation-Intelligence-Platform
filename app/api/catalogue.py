"""Research paper catalogue, insights, summaries and TRL scoring."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user, require_role
from app.models import AnalysisRun, Paper
from app.schemas import PaperIn, SummaryIn
from app.services.insights import (
    citation_summary, extract_keywords, group_by_theme, top_venues, year_trend,
)
from app.services.summariser import summarise
from app.services.trl import TRL_LABELS, score_paper, trl_distribution

router = APIRouter(prefix="/api/papers", tags=["02b papers and insights"])


def paper_dict(p: Paper) -> dict:
    return {
        "id": p.id, "title": p.title, "abstract": p.abstract, "authors": p.authors,
        "year": p.year, "venue": p.venue, "doi": p.doi, "keywords": p.keywords,
        "trl": p.trl, "citations": p.citations,
    }


@router.post("", status_code=201,
             dependencies=[Depends(require_role("researcher", "founder", "innovation_manager", "admin"))])
def create_paper(payload: PaperIn, db: Session = Depends(get_db)):
    if payload.doi and db.query(Paper).filter(Paper.doi == payload.doi).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "a paper with that DOI already exists")
    paper = Paper(**payload.model_dump())
    db.add(paper)
    db.commit()
    return {"paper": paper_dict(paper)}


@router.get("")
def list_papers(
    q: str | None = Query(default=None, description="search title, abstract, venue"),
    year: int | None = None,
    venue: str | None = None,
    min_trl: int | None = Query(default=None, ge=1, le=9),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Paper)
    if q:
        like = "%%%s%%" % q
        query = query.filter(or_(Paper.title.ilike(like), Paper.abstract.ilike(like),
                                 Paper.venue.ilike(like)))
    if year:
        query = query.filter(Paper.year == year)
    if venue:
        query = query.filter(Paper.venue.ilike(venue))
    if min_trl:
        query = query.filter(Paper.trl >= min_trl)
    total = query.count()
    rows = query.order_by(Paper.id.desc()).offset(offset).limit(limit).all()
    return {"total": total, "limit": limit, "offset": offset,
            "papers": [paper_dict(p) for p in rows]}


@router.get("/insights")
def insights_overview(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    papers = db.query(Paper).all()
    return {
        "papers": len(papers),
        "trend": year_trend(papers),
        "keywords": extract_keywords(" ".join(p.title + " " + (p.abstract or "") for p in papers), 12),
        "themes": group_by_theme(papers),
        "venues": top_venues(papers),
        "citations": citation_summary(papers),
    }


@router.get("/trl/levels")
def trl_levels(user: dict = Depends(current_user)):
    return {"levels": [{"trl": k, "label": v} for k, v in sorted(TRL_LABELS.items())]}


@router.get("/trl/distribution")
def trl_dist(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return trl_distribution(db.query(Paper).all())


@router.get("/{paper_id}")
def get_paper(paper_id: int, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    return {"paper": paper_dict(paper)}


@router.post("/{paper_id}/score-trl")
def score_trl(paper_id: int, persist: bool = False, user: dict = Depends(current_user),
              db: Session = Depends(get_db)):
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    result = score_paper(paper)
    if persist:
        paper.trl = result["trl"]
        db.add(AnalysisRun(kind="trl_scored", params={"paper_id": paper_id},
                           result_summary="trl %d" % result["trl"]))
        db.commit()
    return {"paper_id": paper_id, **result}


@router.post("/{paper_id}/summarise")
def summarise_paper(paper_id: int, max_sentences: int = Query(default=3, ge=1, le=8),
                    user: dict = Depends(current_user), db: Session = Depends(get_db)):
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    result = summarise(paper.abstract or paper.title, max_sentences)
    db.add(AnalysisRun(kind="summary_paper", params={"paper_id": paper_id},
                       result_summary=result["method"]))
    db.commit()
    return {"paper_id": paper_id, "title": paper.title, **result}


@router.post("/summarise")
def summarise_text(payload: SummaryIn, user: dict = Depends(current_user),
                   db: Session = Depends(get_db)):
    result = summarise(payload.text, payload.max_sentences)
    db.add(AnalysisRun(kind="summary_text", params={"chars": len(payload.text)},
                       result_summary=result["method"]))
    db.commit()
    return result


@router.patch("/{paper_id}")
def update_paper(paper_id: int, payload: PaperIn,
                 user: dict = Depends(require_role("researcher", "founder",
                                                   "innovation_manager", "admin")),
                 db: Session = Depends(get_db)):
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    for key, value in payload.model_dump().items():
        setattr(paper, key, value)
    db.commit()
    return {"paper": paper_dict(paper)}


@router.delete("/{paper_id}", status_code=204)
def delete_paper(paper_id: int, user: dict = Depends(require_role("admin")),
                 db: Session = Depends(get_db)):
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    db.delete(paper)
    db.add(AnalysisRun(kind="paper_deleted", params={"paper_id": paper_id}, result_summary="deleted"))
    db.commit()
    return None
