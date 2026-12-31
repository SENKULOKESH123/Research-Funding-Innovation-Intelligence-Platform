"""Module 7: innovation scoring engine endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user
from app.models import AnalysisRun, Grant, Paper, Patent
from app.schemas import ScoreIn, ScorePaperIn
from app.services.grants import rank_grants
from app.services.scoring import WEIGHTS, innovation_score, novelty_from_citations

router = APIRouter(prefix="/api/innovation-score", tags=["07 innovation scoring"])


@router.get("/weights")
def weights():
    return {"weights": {k: round(v * 100, 1) for k, v in WEIGHTS.items()},
            "total": round(sum(WEIGHTS.values()) * 100, 1)}


@router.post("")
def score(payload: ScoreIn, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    try:
        result = innovation_score(payload.model_dump())
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error))
    db.add(AnalysisRun(kind="innovation_score", params=payload.model_dump(),
                       result_summary="score %s" % result["score"]))
    db.commit()
    return result


@router.post("/paper/{paper_id}")
def score_paper_by_id(paper_id: int, payload: ScorePaperIn, user: dict = Depends(current_user),
                      db: Session = Depends(get_db)):
    """Score a catalogued paper. Novelty is derived from its citation record."""
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    components = payload.model_dump()
    components.pop("paper_id", None)
    components["research_novelty"] = novelty_from_citations(paper.citations, paper.year)
    result = innovation_score(components)
    db.add(AnalysisRun(kind="innovation_score_paper", params={"paper_id": paper_id},
                       result_summary="score %s" % result["score"]))
    db.commit()
    return {"paper_id": paper_id, "title": paper.title,
            "novelty_note": "%d citations in %s" % (paper.citations or 0, paper.year or "an unlisted year"),
            **result}


@router.get("/portfolio")
def portfolio(limit: int = 20, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Innovation scores for every paper in the catalogue, with the inputs used."""
    papers = db.query(Paper).all()
    patents = db.query(Patent).all()
    grants = db.query(Grant).all()
    rows = []
    for paper in papers:
        keywords = paper.keywords or []
        related_patents = [p for p in patents
                           if {k.lower() for k in (p.keywords or [])} & {k.lower() for k in keywords}]
        related_grants = [g for g in grants
                          if {t.lower() for t in (g.themes or [])} & {k.lower() for k in keywords}]
        components = {
            "research_novelty": novelty_from_citations(paper.citations, paper.year),
            "patent_strength": min(100, 25 * len(related_patents) + (paper.trl or 0) * 5),
            "technology_maturity": (paper.trl or 1) * 11,
            "market_potential": min(100, 20 * len(related_grants) + (paper.citations or 0)),
            "funding_relevance": min(100, 30 * len(related_grants)),
        }
        result = innovation_score(components)
        rows.append({
            "paper_id": paper.id, "title": paper.title, "trl": paper.trl,
            "score": result["score"], "band": result["band"],
            "top_driver": result["top_driver"], "components": components,
            "related_patents": len(related_patents), "related_grants": len(related_grants),
        })
    rows.sort(key=lambda r: (-r["score"], r["paper_id"]))
    return {"total": len(rows), "portfolio": rows[:limit],
            "mean_score": round(sum(r["score"] for r in rows) / len(rows), 1) if rows else 0.0}
