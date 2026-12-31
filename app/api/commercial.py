"""Module 8: commercialization recommendation endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user
from app.models import Grant, Paper, Patent
from app.schemas import ScoreIn
from app.services.commercial import recommend
from app.services.scoring import innovation_score, novelty_from_citations

router = APIRouter(prefix="/api/commercialization", tags=["08 commercialization"])


@router.post("")
def commercialise(payload: ScoreIn, trl: int = 6, user: dict = Depends(current_user)):
    """Recommendation straight from supplied component scores."""
    scored = innovation_score(payload.model_dump())
    result = recommend(
        trl=trl, innovation_score=scored["score"],
        patent_strength=payload.patent_strength,
        funding_relevance=payload.funding_relevance,
        market_potential=payload.market_potential,
    )
    return {"score": scored["score"], "band": scored["band"], **result}


@router.get("/paper/{paper_id}")
def commercialise_paper(paper_id: int, user: dict = Depends(current_user),
                        db: Session = Depends(get_db)):
    """Recommendation for a catalogued paper, built from the evidence around it."""
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper not found")
    keywords = {k.lower() for k in (paper.keywords or [])}
    patents = db.query(Patent).all()
    grants = db.query(Grant).all()
    related_patents = [p for p in patents
                       if {k.lower() for k in (p.keywords or [])} & keywords]
    related_grants = [g for g in grants if {t.lower() for t in (g.themes or [])} & keywords]
    components = {
        "research_novelty": novelty_from_citations(paper.citations, paper.year),
        "patent_strength": min(100, 25 * len(related_patents) + (paper.trl or 0) * 5),
        "technology_maturity": (paper.trl or 1) * 11,
        "market_potential": min(100, 20 * len(related_grants) + (paper.citations or 0)),
        "funding_relevance": min(100, 30 * len(related_grants)),
    }
    scored = innovation_score(components)
    result = recommend(
        trl=paper.trl or 1, innovation_score=scored["score"],
        patent_strength=components["patent_strength"],
        funding_relevance=components["funding_relevance"],
        market_potential=components["market_potential"],
    )
    return {
        "paper_id": paper.id, "title": paper.title, "trl": paper.trl or 1,
        "score": scored["score"], "band": scored["band"], "components": components,
        "related_patents": len(related_patents), "related_grants": len(related_grants), **result,
    }


@router.get("/portfolio")
def portfolio(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Route counts across the whole catalogue, for the innovation manager view."""
    papers = db.query(Paper).all()
    counts: dict = {}
    rows = []
    for paper in papers:
        keywords = {k.lower() for k in (paper.keywords or [])}
        patents = db.query(Patent).all()
        related_patents = [p for p in patents
                           if {k.lower() for k in (p.keywords or [])} & keywords]
        components = {
            "research_novelty": novelty_from_citations(paper.citations, paper.year),
            "patent_strength": min(100, 25 * len(related_patents) + (paper.trl or 0) * 5),
            "technology_maturity": (paper.trl or 1) * 11,
            "market_potential": min(100, (paper.citations or 0)),
            "funding_relevance": 40 if keywords else 0,
        }
        scored = innovation_score(components)
        result = recommend(
            trl=paper.trl or 1, innovation_score=scored["score"],
            patent_strength=components["patent_strength"],
            funding_relevance=components["funding_relevance"],
            market_potential=components["market_potential"],
        )
        counts[result["recommended_route"]] = counts.get(result["recommended_route"], 0) + 1
        rows.append({"paper_id": paper.id, "title": paper.title, "trl": paper.trl,
                     "score": scored["score"], "route": result["recommended_route"],
                     "startup_ready": result["startup_ready"]})
    rows.sort(key=lambda r: (-r["score"], r["paper_id"]))
    return {
        "total": len(rows),
        "routes": [{"route": name, "papers": count}
                   for name, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))],
        "startup_ready": len([r for r in rows if r["startup_ready"]]),
        "papers": rows,
    }
