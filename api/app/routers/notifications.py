from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from ..database import get_db
from ..models import Notification, User
from ..schemas.system import NotificationResponse, NotificationCreate
from ..middleware.auth import get_current_active_user, require_roles
from ..services.notification_service import notification_service
from ..services.email_service import email_service

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


@router.get("/", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    notifications = notification_service.get_user_notifications(
        db, current_user.id, unread_only, limit
    )
    return [NotificationResponse.model_validate(n) for n in notifications]


@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    count = notification_service.get_unread_count(db, current_user.id)
    return {"unread_count": count}


@router.put("/{notification_id}/read", response_model=NotificationResponse)
async def mark_as_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    notification = notification_service.mark_as_read(db, notification_id)
    return NotificationResponse.model_validate(notification)


@router.put("/mark-all-read")
async def mark_all_as_read(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    count = notification_service.mark_all_as_read(db, current_user.id)
    return {"message": f"{count} notifications marked as read"}


@router.post("/send", response_model=NotificationResponse)
async def send_notification(
    notification_data: NotificationCreate,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    # Check if target user exists
    target_user = db.query(User).filter(User.id == notification_data.user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user not found"
        )

    notification = await notification_service.create_notification(
        db,
        notification_data.user_id,
        notification_data.title,
        notification_data.message,
        notification_data.notification_type,
        notification_data.link
    )

    return NotificationResponse.model_validate(notification)


@router.post("/broadcast")
async def broadcast_notification(
    title: str,
    message: str,
    notification_type: Optional[str] = None,
    link: Optional[str] = None,
    role_filter: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    # Get target users
    query = db.query(User).filter(User.is_active == True)

    if role_filter:
        query = query.join(User.roles).filter(User.roles.any(name=role_filter))

    users = query.all()

    count = 0
    for user in users:
        await notification_service.create_notification(
            db, user.id, title, message, notification_type, link
        )
        count += 1

    return {"message": f"Notification sent to {count} users"}


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    db.delete(notification)
    db.commit()

    return {"message": "Notification deleted"}


@router.post("/test-email")
async def send_test_email(
    recipient: str,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Send a test email to verify SMTP configuration."""
    try:
        success = await email_service.send_test_email(recipient, db)
        if success:
            return {"message": f"Test email sent successfully to {recipient}"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send test email. Check your email configuration."
            )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send test email: {str(e)}"
        )
