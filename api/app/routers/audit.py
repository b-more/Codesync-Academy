from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional, List
from uuid import UUID
from datetime import datetime, date
from pydantic import BaseModel

from ..database import get_db
from ..models import AuditLog, User
from ..middleware.auth import require_roles

router = APIRouter(prefix="/api/v1/audit", tags=["Audit Logs"])


class AuditLogResponse(BaseModel):
    id: UUID
    user_id: Optional[UUID]
    user_email: Optional[str]
    user_name: Optional[str]
    action: str
    entity_type: Optional[str]
    entity_id: Optional[UUID]
    old_values: Optional[dict]
    new_values: Optional[dict]
    ip_address: Optional[str]
    user_agent: Optional[str]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    total: int
    page: int
    per_page: int
    logs: List[AuditLogResponse]


@router.get("/", response_model=AuditLogListResponse)
async def list_audit_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    user_id: Optional[UUID] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[UUID] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """List audit logs with filtering and pagination"""
    query = db.query(AuditLog)

    # Apply filters
    if user_id:
        query = query.filter(AuditLog.user_id == user_id)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if entity_id:
        query = query.filter(AuditLog.entity_id == entity_id)
    if start_date:
        query = query.filter(AuditLog.created_at >= datetime.combine(start_date, datetime.min.time()))
    if end_date:
        query = query.filter(AuditLog.created_at <= datetime.combine(end_date, datetime.max.time()))

    # Get total count
    total = query.count()

    # Apply pagination
    offset = (page - 1) * per_page
    logs = query.order_by(desc(AuditLog.created_at)).offset(offset).limit(per_page).all()

    # Get user info for each log
    user_ids = set(log.user_id for log in logs if log.user_id)
    users = {}
    if user_ids:
        user_records = db.query(User).filter(User.id.in_(user_ids)).all()
        users = {u.id: u for u in user_records}

    # Build response
    log_responses = []
    for log in logs:
        user = users.get(log.user_id)
        log_responses.append(AuditLogResponse(
            id=log.id,
            user_id=log.user_id,
            user_email=user.email if user else None,
            user_name=f"{user.first_name} {user.last_name}" if user else None,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            old_values=log.old_values,
            new_values=log.new_values,
            ip_address=log.ip_address,
            user_agent=log.user_agent,
            created_at=log.created_at
        ))

    return AuditLogListResponse(
        total=total,
        page=page,
        per_page=per_page,
        logs=log_responses
    )


@router.get("/actions")
async def list_action_types(
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Get all unique action types in the audit log"""
    actions = db.query(AuditLog.action).distinct().all()
    return [a[0] for a in actions]


@router.get("/entity-types")
async def list_entity_types(
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Get all unique entity types in the audit log"""
    types = db.query(AuditLog.entity_type).distinct().filter(AuditLog.entity_type != None).all()
    return [t[0] for t in types]


@router.get("/user/{user_id}")
async def get_user_activity(
    user_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Get all audit logs for a specific user"""
    logs = db.query(AuditLog).filter(
        AuditLog.user_id == user_id
    ).order_by(desc(AuditLog.created_at)).limit(limit).all()

    user = db.query(User).filter(User.id == user_id).first()

    return {
        "user_id": str(user_id),
        "user_email": user.email if user else None,
        "user_name": f"{user.first_name} {user.last_name}" if user else None,
        "logs": [{
            "id": str(log.id),
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": str(log.entity_id) if log.entity_id else None,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat()
        } for log in logs]
    }


@router.get("/entity/{entity_type}/{entity_id}")
async def get_entity_history(
    entity_type: str,
    entity_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Get all audit logs for a specific entity"""
    logs = db.query(AuditLog).filter(
        AuditLog.entity_type == entity_type,
        AuditLog.entity_id == entity_id
    ).order_by(desc(AuditLog.created_at)).limit(limit).all()

    # Get user info
    user_ids = set(log.user_id for log in logs if log.user_id)
    users = {}
    if user_ids:
        user_records = db.query(User).filter(User.id.in_(user_ids)).all()
        users = {u.id: u for u in user_records}

    return {
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "logs": [{
            "id": str(log.id),
            "action": log.action,
            "user_id": str(log.user_id) if log.user_id else None,
            "user_name": f"{users[log.user_id].first_name} {users[log.user_id].last_name}" if log.user_id and log.user_id in users else None,
            "old_values": log.old_values,
            "new_values": log.new_values,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat()
        } for log in logs]
    }


@router.get("/stats")
async def get_audit_stats(
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Get audit log statistics"""
    from sqlalchemy import func
    from datetime import timedelta

    cutoff = datetime.utcnow() - timedelta(days=days)

    # Total logs
    total = db.query(func.count(AuditLog.id)).filter(
        AuditLog.created_at >= cutoff
    ).scalar()

    # Logs by action
    by_action = db.query(
        AuditLog.action,
        func.count(AuditLog.id).label('count')
    ).filter(
        AuditLog.created_at >= cutoff
    ).group_by(AuditLog.action).order_by(desc('count')).limit(10).all()

    # Logs by entity type
    by_entity = db.query(
        AuditLog.entity_type,
        func.count(AuditLog.id).label('count')
    ).filter(
        AuditLog.created_at >= cutoff,
        AuditLog.entity_type != None
    ).group_by(AuditLog.entity_type).all()

    # Most active users
    active_users = db.query(
        AuditLog.user_id,
        func.count(AuditLog.id).label('count')
    ).filter(
        AuditLog.created_at >= cutoff,
        AuditLog.user_id != None
    ).group_by(AuditLog.user_id).order_by(desc('count')).limit(10).all()

    # Get user names
    user_ids = [u[0] for u in active_users]
    users = {}
    if user_ids:
        user_records = db.query(User).filter(User.id.in_(user_ids)).all()
        users = {u.id: f"{u.first_name} {u.last_name}" for u in user_records}

    return {
        "period_days": days,
        "total_logs": total,
        "by_action": [{"action": a, "count": c} for a, c in by_action],
        "by_entity_type": [{"entity_type": e, "count": c} for e, c in by_entity],
        "most_active_users": [
            {"user_id": str(uid), "name": users.get(uid, "Unknown"), "count": c}
            for uid, c in active_users
        ]
    }
