"""Module 10: notification and alert system."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import current_user
from app.models import Grant, Notification, Paper, Patent, Subscription, Technology, User
from app.schemas import SubscriptionIn
from app.services.grants import score_grant

router = APIRouter(prefix="/api/notifications", tags=["10 notifications"])

KIND_LABELS = {
    "funding": "New funding match",
    "patent": "Patent activity",
    "technology": "Emerging technology",
    "trend": "Research trend update",
}


def me_row(db: Session, user: dict) -> User:
    row = db.query(User).filter(User.email == user["sub"]).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "account no longer exists")
    return row


def subscription_dict(row: Subscription) -> dict:
    return {"id": row.id, "kind": row.kind, "label": row.label, "keywords": row.keywords,
            "is_active": row.is_active, "created_at": row.created_at.isoformat()}


def notification_dict(row: Notification) -> dict:
    return {"id": row.id, "kind": row.kind, "title": row.title, "body": row.body,
            "link": row.link, "is_read": row.is_read, "created_at": row.created_at.isoformat()}


def matches(keywords, wanted) -> bool:
    if not wanted:
        return True
    left = {str(k).lower() for k in keywords or []}
    return bool(left & {str(w).lower() for w in wanted})


@router.post("/subscriptions", status_code=201)
def create_subscription(payload: SubscriptionIn, user: dict = Depends(current_user),
                        db: Session = Depends(get_db)):
    me = me_row(db, user)
    row = Subscription(user_id=me.id, kind=payload.kind, label=payload.label,
                       keywords=payload.keywords)
    db.add(row)
    db.commit()
    return {"subscription": subscription_dict(row)}


@router.get("/subscriptions")
def list_subscriptions(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = me_row(db, user)
    rows = db.query(Subscription).filter(Subscription.user_id == me.id).order_by(Subscription.id).all()
    return {"total": len(rows), "subscriptions": [subscription_dict(r) for r in rows]}


@router.delete("/subscriptions/{subscription_id}", status_code=204)
def delete_subscription(subscription_id: int, user: dict = Depends(current_user),
                        db: Session = Depends(get_db)):
    me = me_row(db, user)
    row = db.get(Subscription, subscription_id)
    if not row or row.user_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "subscription not found")
    db.delete(row)
    db.commit()
    return None


@router.post("/run")
def run_alerts(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    """Evaluate every active subscription for this user and raise notifications.

    Run endpoints are idempotent per user and label: an existing unread
    notification with the same title is updated rather than duplicated.
    """
    me = me_row(db, user)
    subscriptions = db.query(Subscription).filter(
        Subscription.user_id == me.id, Subscription.is_active.is_(True)
    ).all()
    created = 0
    raised = []

    for subscription in subscriptions:
        titles = []
        if subscription.kind == "funding":
            for grant in db.query(Grant).all():
                if not matches(grant.themes, subscription.keywords):
                    continue
                scored = score_grant(grant, subscription.keywords)
                if scored["open"] and scored["score"] >= 40:
                    titles.append((grant.title,
                                   "Score %s for %s. Deadline %s." % (
                                       scored["score"], subscription.label,
                                       grant.deadline or "not listed"),
                                   "/api/funding/%d" % grant.id))
        elif subscription.kind == "patent":
            for patent in db.query(Patent).all():
                if matches(patent.keywords or [patent.title], subscription.keywords):
                    titles.append((patent.title,
                                   "Patent by %s filed %s." % (patent.assignee or "an unnamed assignee",
                                                              patent.filing_date or patent.year or "unknown"),
                                   "/api/patents/%d" % patent.id))
        elif subscription.kind == "technology":
            for technology in db.query(Technology).all():
                if matches(technology.keywords or [technology.name], subscription.keywords):
                    titles.append((technology.name,
                                   "Stage %s, adoption %d/100." % (
                                       technology.maturity_stage or "unknown",
                                       technology.adoption_score),
                                   "/api/technologies/%s" % technology.name))
        elif subscription.kind == "trend":
            papers = [p for p in db.query(Paper).all()
                      if matches(p.keywords or [p.title], subscription.keywords)]
            if papers:
                years = sorted({int(p.year) for p in papers if p.year})
                titles.append(("Research trend for %s" % subscription.label,
                               "%d papers across %s." % (
                                   len(papers), ", ".join(str(y) for y in years) or "no dated papers"),
                               "/api/research-trends"))

        for title, body, link in titles[:5]:
            existing = db.query(Notification).filter(
                Notification.user_id == me.id, Notification.title == title
            ).first()
            if existing:
                existing.body = body
                continue
            db.add(Notification(user_id=me.id, kind=subscription.kind, title=title,
                                body=body, link=link))
            created += 1
            raised.append({"kind": subscription.kind, "title": title})
    db.commit()
    return {"subscriptions": len(subscriptions), "created": created, "notifications": raised}


@router.get("")
def list_notifications(unread_only: bool = False, limit: int = 50,
                       user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = me_row(db, user)
    query = db.query(Notification).filter(Notification.user_id == me.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.id.desc()).limit(limit).all()
    total = query.count()
    unread = db.query(Notification).filter(
        Notification.user_id == me.id, Notification.is_read.is_(False)
    ).count()
    return {"total": total, "unread": unread,
            "notifications": [notification_dict(r) for r in rows]}


@router.post("/{notification_id}/read")
def mark_read(notification_id: int, user: dict = Depends(current_user),
              db: Session = Depends(get_db)):
    me = me_row(db, user)
    row = db.get(Notification, notification_id)
    if not row or row.user_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "notification not found")
    row.is_read = True
    db.commit()
    return {"notification": notification_dict(row)}


@router.post("/read-all")
def mark_all_read(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    me = me_row(db, user)
    rows = db.query(Notification).filter(
        Notification.user_id == me.id, Notification.is_read.is_(False)
    ).all()
    for row in rows:
        row.is_read = True
    db.commit()
    return {"marked": len(rows)}
