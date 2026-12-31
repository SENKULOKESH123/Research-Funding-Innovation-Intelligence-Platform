"""Module 11: reports and export endpoints."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user
from app.models import AnalysisRun, Grant, Paper, Patent
from app.schemas import ReportIn
from app.services import reports as service
from app.services import trends as trend_service
from app.services.commercial import recommend
from app.services.scoring import innovation_score, novelty_from_citations

router = APIRouter(prefix="/api/reports", tags=["11 reports"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "json": "application/json",
}


def collect(db: Session) -> dict:
    """Everything any report kind can draw from, computed once."""
    papers = db.query(Paper).all()
    patents = db.query(Patent).all()
    grants = db.query(Grant).all()
    recommendations = []
    for paper in papers:
        keywords = {k.lower() for k in (paper.keywords or [])}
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
        result = recommend(trl=paper.trl or 1, innovation_score=scored["score"],
                           patent_strength=components["patent_strength"],
                           funding_relevance=components["funding_relevance"],
                           market_potential=components["market_potential"])
        recommendations.append({
            "item": paper.title, "route": result["recommended_route"],
            "score": scored["score"], "startup_ready": result["startup_ready"],
        })
    return {
        "counts": {
            "papers": len(papers), "patents": len(patents), "grants": len(grants),
            "users": db.query(AnalysisRun).count(),
        },
        "grants": [
            {"id": g.id, "title": g.title, "funder": g.funder, "amount_inr": g.amount_inr,
             "deadline": g.deadline, "themes": g.themes}
            for g in grants
        ],
        "patents": [
            {"id": p.id, "title": p.title, "assignee": p.assignee, "year": p.year,
             "cluster_id": p.cluster_id, "citations": p.citations}
            for p in patents
        ],
        "trend": trend_service.papers_per_year(papers),
        "keyword_trend": trend_service.keyword_trend(papers),
        "recommendations": recommendations,
    }


def build(payload: ReportIn, db: Session) -> Response:
    report = service.build_report(payload.kind, collect(db), payload.title)
    filename = "%s.%s" % (payload.kind, "xlsx" if payload.format == "excel" else payload.format)
    headers = {"Content-Disposition": 'attachment; filename="%s"' % filename}
    if payload.format == "pdf":
        return Response(content=service.to_pdf(report), media_type=MEDIA_TYPES["pdf"], headers=headers)
    if payload.format == "excel":
        return Response(content=service.to_excel(report), media_type=MEDIA_TYPES["excel"], headers=headers)
    return Response(content=json.dumps(report), media_type=MEDIA_TYPES["json"], headers=headers)


def checked(**kwargs) -> ReportIn:
    """Validate a report request from a route and report bad input as 422."""
    try:
        return ReportIn(**kwargs)
    except ValidationError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            error.errors()[0].get("msg", "invalid report request"))


@router.post("/generate")
def generate(payload: ReportIn, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return build(payload, db)


@router.get("/{kind}")
def download(kind: str, format: str = "pdf", title: str | None = None,
             user: dict = Depends(current_user), db: Session = Depends(get_db)):
    return build(checked(kind=kind, title=title, format=format), db)


@router.get("")
def preview(kind: str = "innovation_intelligence", title: str | None = None,
            user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """The same report as JSON, so the front end can render it before export."""
    payload = checked(kind=kind, title=title, format="json")
    return service.build_report(payload.kind, collect(db), payload.title)
