"""Module 3: funding opportunity discovery, search and matching."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user, require_role
from app.models import AnalysisRun, Grant, Paper, ResearchProfile, SavedSearch, User
from app.schemas import GrantIn, MatchIn
from app.services.grants import rank_grants, score_grant

router = APIRouter(prefix="/api/funding", tags=["03 funding discovery"])


def grant_dict(g: Grant) -> dict:
    return {
        "id": g.id, "title": g.title, "funder": g.funder, "funder_type": g.funder_type,
        "country": g.country, "amount_inr": g.amount_inr, "deadline": g.deadline,
        "eligibility": g.eligibility, "themes": g.themes, "url": g.url, "paper_id": g.paper_id,
    }


@router.post("", status_code=201,
             dependencies=[Depends(require_role("researcher", "founder", "innovation_manager", "admin"))])
def create_grant(payload: GrantIn, db: Session = Depends(get_db)):
    if payload.paper_id and not db.get(Paper, payload.paper_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "paper_id does not exist")
    grant = Grant(**payload.model_dump())
    db.add(grant)
    db.commit()
    return {"grant": grant_dict(grant)}


@router.get("")
def list_grants(
    q: str | None = Query(default=None, description="search title, funder, themes"),
    funder: str | None = None,
    funder_type: str | None = None,
    theme: str | None = None,
    country: str | None = None,
    min_amount: float | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Grant)
    if q:
        like = "%%%s%%" % q
        query = query.filter(or_(Grant.title.ilike(like), Grant.funder.ilike(like),
                                 Grant.eligibility.ilike(like)))
    if funder:
        query = query.filter(Grant.funder.ilike("%%%s%%" % funder))
    if funder_type:
        query = query.filter(Grant.funder_type.ilike(funder_type))
    if country:
        query = query.filter(Grant.country.ilike(country))
    if min_amount:
        query = query.filter(Grant.amount_inr >= min_amount)
    rows = query.order_by(Grant.id.desc()).limit(limit).all()
    if theme:
        wanted = theme.lower()
        rows = [g for g in rows if wanted in {t.lower() for t in (g.themes or [])}]
    return {"total": len(rows), "grants": [grant_dict(g) for g in rows]}


@router.get("/funders")
def funder_breakdown(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """How many calls each funder has, and the money on the table."""
    rows = db.query(Grant).all()
    buckets: dict = {}
    for grant in rows:
        key = grant.funder
        entry = buckets.setdefault(key, {"funder": key, "calls": 0, "amount_inr": 0.0,
                                        "funder_type": grant.funder_type, "country": grant.country})
        entry["calls"] += 1
        entry["amount_inr"] += grant.amount_inr or 0
    ordered = sorted(buckets.values(), key=lambda e: (-e["calls"], -e["amount_inr"], e["funder"]))
    return {"total": len(ordered), "funders": ordered}


@router.post("/search")
def search_funding(filters: dict, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Filter set as a JSON body: funder, country, themes, min_amount, open_only."""
    rows = db.query(Grant).all()
    funder = (filters.get("funder") or "").lower()
    country = (filters.get("country") or "").lower()
    themes = {str(t).lower() for t in (filters.get("themes") or [])}
    min_amount = float(filters.get("min_amount") or 0)
    open_only = bool(filters.get("open_only"))

    matched = []
    for grant in rows:
        if funder and funder not in (grant.funder or "").lower():
            continue
        if country and country not in (grant.country or "").lower():
            continue
        if themes and not themes & {t.lower() for t in (grant.themes or [])}:
            continue
        if grant.amount_inr < min_amount:
            continue
        if open_only and not score_grant(grant, [])["open"]:
            continue
        matched.append(grant_dict(grant))
    db.add(AnalysisRun(kind="funding_search", params=filters,
                       result_summary="%d grants" % len(matched)))
    db.commit()
    return {"filters": filters, "total": len(matched), "grants": matched}


@router.get("/recommendations")
def recommendations(only_open: bool = False, limit: int = Query(default=10, ge=1, le=50),
                    user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Rank every call against the themes on the caller's research profile."""
    me = db.query(User).filter(User.email == user["sub"]).first()
    profile = db.query(ResearchProfile).filter(ResearchProfile.user_id == me.id).first() if me else None
    themes = list((profile.keywords if profile else []) or []) + list((profile.domains if profile else []) or [])
    ranked = rank_grants(db.query(Grant).all(), themes, only_open=only_open)[:limit]
    return {"themes_used": sorted(set(themes)), "count": len(ranked), "matches": ranked}


@router.post("/match")
def match(payload: MatchIn, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    ranked = rank_grants(db.query(Grant).all(), payload.themes, only_open=payload.only_open)
    db.add(AnalysisRun(kind="grant_match", params={"themes": payload.themes, "only_open": payload.only_open},
                       result_summary="%d grants scored" % len(ranked)))
    db.commit()
    return {"themes": payload.themes, "count": len(ranked), "matches": ranked}


@router.post("/compare")
def compare(payload: dict, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Side by side eligibility and money for a short list of grant ids."""
    ids = [int(i) for i in (payload.get("grant_ids") or [])]
    if not ids:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "grant_ids cannot be empty")
    themes = payload.get("themes") or []
    rows = []
    for grant_id in ids:
        grant = db.get(Grant, grant_id)
        if not grant:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "grant %d not found" % grant_id)
        scored = score_grant(grant, themes)
        rows.append({
            "grant_id": grant.id, "title": grant.title, "funder": grant.funder,
            "amount_inr": grant.amount_inr, "deadline": grant.deadline,
            "eligibility": grant.eligibility, "score": scored["score"],
            "days_left": scored["days_left"], "open": scored["open"],
        })
    rows.sort(key=lambda r: (-r["score"] or 0, r["grant_id"]))
    return {"count": len(rows), "comparison": rows}


@router.post("/save", status_code=201)
def save_funding(payload: dict, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Save a funding search under a name so it can be re-run later."""
    me = db.query(User).filter(User.email == user["sub"]).first()
    name = str(payload.get("name", "")).strip()
    if len(name) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "name is required")
    if db.query(SavedSearch).filter(SavedSearch.user_id == me.id, SavedSearch.name == name).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "a saved search with that name already exists")
    row = SavedSearch(user_id=me.id, name=name, query=payload.get("query") or {})
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name, "query": row.query}


@router.get("/saved")
def list_saved(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = db.query(User).filter(User.email == user["sub"]).first()
    rows = db.query(SavedSearch).filter(SavedSearch.user_id == me.id).order_by(SavedSearch.id).all()
    return {"saved_searches": [{"id": r.id, "name": r.name, "query": r.query} for r in rows]}


@router.delete("/saved/{search_id}", status_code=204)
def delete_saved(search_id: int, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = db.query(User).filter(User.email == user["sub"]).first()
    row = db.get(SavedSearch, search_id)
    if not row or row.user_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "saved search not found")
    db.delete(row)
    db.commit()
    return None


@router.get("/{grant_id}")
def get_grant(grant_id: int, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    grant = db.get(Grant, grant_id)
    if not grant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "grant not found")
    return {"grant": grant_dict(grant)}


@router.delete("/{grant_id}", status_code=204, dependencies=[Depends(require_role("admin"))])
def delete_grant(grant_id: int, db: Session = Depends(get_db)):
    grant = db.get(Grant, grant_id)
    if not grant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "grant not found")
    db.delete(grant)
    db.commit()
    return None
