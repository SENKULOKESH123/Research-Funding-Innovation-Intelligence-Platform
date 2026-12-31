"""Module 9: dashboard and analytics, one payload per role."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user, require_role
from app.models import (
    AnalysisRun, AuditLog, Grant, Notification, Paper, Patent, Publication, ResearchProfile,
    SavedSearch, Technology, User,
)
from app.services import technology as tech_service
from app.services import trends as trend_service
from app.services.commercial import recommend
from app.services.grants import rank_grants
from app.services.insights import citation_summary, top_venues
from app.services.scoring import innovation_score, novelty_from_citations
from app.services.trl import trl_distribution

router = APIRouter(prefix="/api/dashboard", tags=["09 dashboard"])

LATEST_YEAR = 2026


def base_counts(db: Session) -> dict:
    return {
        "papers": db.query(Paper).count(),
        "patents": db.query(Patent).count(),
        "grants": db.query(Grant).count(),
        "users": db.query(User).count(),
        "technologies": db.query(Technology).count(),
        "analysis_runs": db.query(AnalysisRun).count(),
    }


def my_themes(db: Session, user: dict) -> list:
    row = db.query(User).filter(User.email == user["sub"]).first()
    if not row:
        return []
    profile = db.query(ResearchProfile).filter(ResearchProfile.user_id == row.id).first()
    if not profile:
        return []
    return list(profile.keywords or []) + list(profile.domains or [])


@router.get("")
def dashboard(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Role independent summary every dashboard card can read."""
    papers = db.query(Paper).all()
    grants = db.query(Grant).all()
    return {
        "counts": base_counts(db),
        "trend": trend_service.papers_per_year(papers),
        "trl": trl_distribution(papers),
        "venues": top_venues(papers),
        "citations": citation_summary(papers),
        "themes": sorted({t for p in papers for t in (p.keywords or [])}),
        "top_grants": rank_grants(grants, my_themes(db, user))[:5],
    }


@router.get("/researcher")
def researcher_dashboard(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Funding recommendations, research trends, publication and patent analytics."""
    me = db.query(User).filter(User.email == user["sub"]).first()
    if not me:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "account no longer exists")
    profile = db.query(ResearchProfile).filter(ResearchProfile.user_id == me.id).first()
    themes = list((profile.keywords if profile else []) or []) + list((profile.domains if profile else []) or [])
    papers = db.query(Paper).all()
    grants = db.query(Grant).all()
    publications = db.query(Publication).filter(Publication.user_id == me.id).all()
    return {
        "themes": sorted(set(themes)),
        "profile_complete": bool(profile and profile.domains and profile.keywords),
        "funding_recommendations": rank_grants(grants, themes)[:10],
        "research_trends": {
            "publication_trend": trend_service.papers_per_year(papers),
            "emerging_topics": trend_service.emerging_topics(papers),
            "hotspots": trend_service.hotspots(papers),
        },
        "publication_analytics": {
            "total": len(publications),
            "citations": sum(p.citations or 0 for p in publications),
            "by_year": _count_by_year(publications),
        },
        "patent_insights": {
            "total": db.query(Patent).count(),
            "holders": tech_service.top_holders(db.query(Patent).all(), 5),
        },
        "innovation_scores": _item_scores(db, papers)[:5],
        "notifications_unread": db.query(Notification).filter(
            Notification.user_id == me.id, Notification.is_read.is_(False)
        ).count(),
    }


def _count_by_year(rows) -> dict:
    counts: dict = {}
    for row in rows:
        key = str(row.year or "undated")
        counts[key] = counts.get(key, 0) + 1
    return counts


def _item_scores(db: Session, papers) -> list:
    patents = db.query(Patent).all()
    grants = db.query(Grant).all()
    rows = []
    for paper in papers:
        keywords = {k.lower() for k in (paper.keywords or [])}
        related_patents = [p for p in patents
                           if {k.lower() for k in (p.keywords or [])} & keywords]
        related_grants = [g for g in grants
                          if {t.lower() for t in (g.themes or [])} & keywords]
        components = {
            "research_novelty": novelty_from_citations(paper.citations, paper.year, LATEST_YEAR),
            "patent_strength": min(100, 25 * len(related_patents) + (paper.trl or 0) * 5),
            "technology_maturity": (paper.trl or 1) * 11,
            "market_potential": min(100, 20 * len(related_grants) + (paper.citations or 0)),
            "funding_relevance": min(100, 30 * len(related_grants)),
        }
        scored = innovation_score(components)
        rows.append({
            "paper_id": paper.id, "title": paper.title, "trl": paper.trl,
            "score": scored["score"], "band": scored["band"],
            "top_driver": scored["top_driver"],
        })
    rows.sort(key=lambda r: (-r["score"], r["paper_id"]))
    return rows


@router.get("/startup")
def startup_dashboard(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Funding opportunities, technology opportunities, patents and commercialization."""
    grants = db.query(Grant).all()
    papers = db.query(Paper).all()
    patents = db.query(Patent).all()
    ranked_papers = _item_scores(db, papers)[:5]
    routes = []
    for row in ranked_papers:
        paper = db.get(Paper, row["paper_id"])
        result = recommend(trl=paper.trl or 1, innovation_score=row["score"],
                           patent_strength=min(100, 25 * len(patents)),
                           funding_relevance=50, market_potential=60)
        routes.append({"paper_id": row["paper_id"], "title": row["title"],
                       "score": row["score"], "route": result["recommended_route"],
                       "startup_ready": result["startup_ready"]})
    return {
        "funding_opportunities": rank_grants(grants, my_themes(db, user))[:10],
        "technology_opportunities": tech_service.opportunity_radar(papers, patents, grants),
        "patent_intelligence": {
            "total": len(patents),
            "holders": tech_service.top_holders(patents, 5),
        },
        "commercialization": routes,
    }


@router.get("/innovation-manager")
def innovation_manager_dashboard(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Portfolio analytics, pipeline tracking, technology and funding analytics."""
    papers = db.query(Paper).all()
    patents = db.query(Patent).all()
    grants = db.query(Grant).all()
    technologies = db.query(Technology).all()
    scores = _item_scores(db, papers)
    bands: dict = {}
    for row in scores:
        bands[row["band"]] = bands.get(row["band"], 0) + 1
    return {
        "counts": base_counts(db),
        "portfolio": {
            "items": len(scores),
            "mean_score": round(sum(r["score"] for r in scores) / len(scores), 1) if scores else 0.0,
            "bands": [{"band": name, "items": count}
                      for name, count in sorted(bands.items(), key=lambda kv: -kv[1])],
            "top_items": scores[:10],
        },
        "pipeline": {
            "trl_distribution": trl_distribution(papers),
            "stages": _pipeline_stages(papers),
        },
        "technology_monitoring": {
            "tracked": [{"name": t.name, "stage": t.maturity_stage,
                         "adoption": t.adoption_score, "growth": t.growth_score}
                        for t in technologies],
            "emerging": tech_service.emerging_technologies(papers, patents),
        },
        "funding_analytics": {
            "calls": len(grants),
            "total_amount_inr": sum(g.amount_inr or 0 for g in grants),
            "by_funder": _by_funder(grants),
        },
    }


def _pipeline_stages(papers) -> list:
    stages = {"concept": 0, "research": 0, "prototype": 0, "pilot": 0, "operational": 0}
    for paper in papers:
        trl = int(paper.trl or 1)
        if trl <= 2:
            stages["concept"] += 1
        elif trl <= 4:
            stages["research"] += 1
        elif trl == 6:
            stages["prototype"] += 1
        elif trl <= 8:
            stages["pilot"] += 1
        else:
            stages["operational"] += 1
    return [{"stage": name, "papers": count} for name, count in stages.items()]


def _by_funder(grants) -> list:
    buckets: dict = {}
    for grant in grants:
        entry = buckets.setdefault(grant.funder, {"funder": grant.funder, "calls": 0, "amount_inr": 0.0})
        entry["calls"] += 1
        entry["amount_inr"] += grant.amount_inr or 0
    return sorted(buckets.values(), key=lambda e: (-e["calls"], -e["amount_inr"], e["funder"]))


@router.get("/admin")
def admin_dashboard(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    """User management, platform analytics, recommendation monitoring, reports."""
    by_role: dict = {}
    for row in db.query(User).all():
        by_role[row.role] = by_role.get(row.role, 0) + 1
    runs: dict = {}
    for run in db.query(AnalysisRun).all():
        runs[run.kind] = runs.get(run.kind, 0) + 1
    return {
        "users": {
            "total": db.query(User).count(),
            "active": db.query(User).filter(User.is_active.is_(True)).count(),
            "by_role": [{"role": name, "users": count} for name, count in sorted(by_role.items())],
        },
        "platform_analytics": base_counts(db),
        "recommendation_monitoring": {
            "saved_searches": db.query(SavedSearch).count(),
            "notifications": db.query(Notification).count(),
            "analysis_runs": [{"kind": name, "runs": count}
                              for name, count in sorted(runs.items(), key=lambda kv: (-kv[1], kv[0]))],
        },
        "reports": {
            "available": sorted({"funding", "patent", "research_trend",
                                 "innovation_intelligence", "commercialization"}),
        },
    }


@router.get("/audit")
def audit(limit: int = 100, user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return {"audit": [
        {"id": r.id, "user_id": r.user_id, "action": r.action, "detail": r.detail,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]}
