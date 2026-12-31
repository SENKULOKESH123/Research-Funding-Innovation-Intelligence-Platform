"""Module 5: patent landscape analysis."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user, require_role
from app.models import AnalysisRun, Patent
from app.schemas import PatentIn
from app.services.patents import assign_clusters, cluster_patents
from app.services.technology import top_holders

router = APIRouter(prefix="/api/patents", tags=["05 patent landscape"])


def patent_dict(p: Patent) -> dict:
    return {
        "id": p.id, "title": p.title, "assignee": p.assignee,
        "publication_number": p.publication_number, "year": p.year,
        "filing_date": p.filing_date, "classification": p.classification,
        "technology_domain": p.technology_domain, "abstract": p.abstract,
        "keywords": p.keywords, "citations": p.citations, "cluster_id": p.cluster_id,
    }


@router.post("", status_code=201,
             dependencies=[Depends(require_role("researcher", "founder", "innovation_manager", "admin"))])
def create_patent(payload: PatentIn, db: Session = Depends(get_db)):
    if payload.publication_number and db.query(Patent).filter(
        Patent.publication_number == payload.publication_number
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "that publication number already exists")
    patent = Patent(**payload.model_dump())
    db.add(patent)
    db.commit()
    return {"patent": patent_dict(patent)}


@router.get("")
def list_patents(
    q: str | None = Query(default=None, description="search title, abstract, assignee"),
    assignee: str | None = None,
    classification: str | None = None,
    domain: str | None = None,
    cluster_id: int | None = None,
    year: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Patent)
    if q:
        like = "%%%s%%" % q
        query = query.filter(or_(Patent.title.ilike(like), Patent.abstract.ilike(like),
                                 Patent.assignee.ilike(like)))
    if assignee:
        query = query.filter(Patent.assignee.ilike("%%%s%%" % assignee))
    if classification:
        # prefix match: "G16H" should find "G16H80/00"
        query = query.filter(Patent.classification.ilike(classification + "%"))
    if domain:
        query = query.filter(Patent.technology_domain.ilike("%%%s%%" % domain))
    if cluster_id is not None:
        query = query.filter(Patent.cluster_id == cluster_id)
    if year:
        query = query.filter(Patent.year == year)
    rows = query.order_by(Patent.id.desc()).limit(limit).all()
    return {"total": len(rows), "patents": [patent_dict(p) for p in rows]}


@router.get("/trend")
def patent_trend(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Filings per year, plus the split by technology domain."""
    rows = db.query(Patent).all()
    years: dict = {}
    domains: dict = {}
    for patent in rows:
        if patent.year:
            years[int(patent.year)] = years.get(int(patent.year), 0) + 1
        key = patent.technology_domain or "unspecified"
        domains[key] = domains.get(key, 0) + 1
    ordered_years = sorted(years)
    return {
        "years": ordered_years,
        "counts": [years[y] for y in ordered_years],
        "by_domain": [
            {"domain": name, "patents": count}
            for name, count in sorted(domains.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
    }


@router.get("/competitors")
def competitor_analysis(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Who is filing, in which domains, and how recently."""
    rows = db.query(Patent).all()
    holders = top_holders(rows, 20)
    for holder in holders:
        group = [p for p in rows if (p.assignee or "unassigned") == holder["assignee"]]
        domains: dict = {}
        for patent in group:
            key = patent.technology_domain or "unspecified"
            domains[key] = domains.get(key, 0) + 1
        holder["domains"] = [
            {"domain": d, "patents": c} for d, c in sorted(domains.items(), key=lambda kv: -kv[1])
        ]
        holder["latest_filing"] = max((p.filing_date or "" for p in group), default="") or None
    return {"total_holders": len(holders), "holders": holders}


@router.post("/clusters")
def run_clustering(threshold: float = Query(default=0.18, ge=0.0, le=1.0),
                   reload: bool = False, user: dict = Depends(current_user),
                   db: Session = Depends(get_db)):
    """Cluster patents by keyword overlap and store the cluster id on each row."""
    patents = db.query(Patent).order_by(Patent.id).all()
    clusters = assign_clusters(db, patents, threshold)
    db.add(AnalysisRun(kind="patent_clustering",
                       params={"threshold": threshold, "patents": len(patents), "reload": reload},
                       result_summary="%d clusters" % len(clusters)))
    db.commit()
    return {"patents": len(patents), "cluster_count": len(clusters), "clusters": clusters}


@router.get("/clusters")
def list_clusters(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    patents = db.query(Patent).order_by(Patent.id).all()
    buckets: dict = {}
    for patent in patents:
        key = patent.cluster_id if patent.cluster_id is not None else 0
        buckets.setdefault(key, []).append(patent)
    return {
        "cluster_count": len(buckets),
        "clusters": [
            {"cluster_id": key, "size": len(group), "patents": [p.id for p in group],
             "titles": [p.title for p in group]}
            for key, group in sorted(buckets.items())
        ],
    }


@router.post("/innovation-map")
def innovation_map(threshold: float = Query(default=0.18, ge=0.0, le=1.0),
                   user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """A drawn map: each cluster becomes a bubble sized by patents and citations."""
    patents = db.query(Patent).order_by(Patent.id).all()
    clusters = cluster_patents(patents, threshold)
    by_id = {p.id: p for p in patents}
    nodes = []
    for cluster in clusters:
        members = [by_id[i] for i in cluster["patents"] if i in by_id]
        holders: dict = {}
        for patent in members:
            key = patent.assignee or "unassigned"
            holders[key] = holders.get(key, 0) + 1
        nodes.append({
            "cluster_id": cluster["cluster_id"],
            "label": ", ".join(cluster["keywords"][:2]) or "cluster",
            "size": cluster["size"],
            "citations": sum(p.citations or 0 for p in members),
            "keywords": cluster["keywords"],
            "top_assignee": max(holders.items(), key=lambda kv: kv[1])[0] if holders else None,
            "years": sorted({int(p.year) for p in members if p.year}),
        })
    return {"nodes": len(nodes), "map": nodes}
