from sqlalchemy.orm import Session
from typing import Optional, List
from uuid import UUID
from ..models import Notification, User
from .email_service import email_service
from .sms_service import sms_service
import logging

logger = logging.getLogger(__name__)


class NotificationService:
    async def create_notification(
        self,
        db: Session,
        user_id: UUID,
        title: str,
        message: str,
        notification_type: Optional[str] = None,
        link: Optional[str] = None
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification

    def get_user_notifications(
        self,
        db: Session,
        user_id: UUID,
        unread_only: bool = False,
        limit: int = 50
    ) -> List[Notification]:
        query = db.query(Notification).filter(Notification.user_id == user_id)
        if unread_only:
            query = query.filter(Notification.is_read == False)
        return query.order_by(Notification.created_at.desc()).limit(limit).all()

    def mark_as_read(self, db: Session, notification_id: UUID) -> Optional[Notification]:
        notification = db.query(Notification).filter(Notification.id == notification_id).first()
        if notification:
            notification.is_read = True
            db.commit()
            db.refresh(notification)
        return notification

    def mark_all_as_read(self, db: Session, user_id: UUID) -> int:
        result = db.query(Notification).filter(
            Notification.user_id == user_id,
            Notification.is_read == False
        ).update({"is_read": True})
        db.commit()
        return result

    def get_unread_count(self, db: Session, user_id: UUID) -> int:
        return db.query(Notification).filter(
            Notification.user_id == user_id,
            Notification.is_read == False
        ).count()

    async def notify_admins(
        self,
        db: Session,
        title: str,
        message: str,
        notification_type: str,
        link: Optional[str] = None
    ):
        # Get all admin users
        admins = db.query(User).join(User.roles).filter(
            User.roles.any(name__in=['superuser', 'admin'])
        ).all()

        for admin in admins:
            await self.create_notification(
                db, admin.id, title, message, notification_type, link
            )

    async def send_application_notifications(
        self,
        db: Session,
        applicant_email: str,
        applicant_phone: Optional[str],
        applicant_name: str,
        course_name: str,
        reference_number: str
    ):
        # Send email
        try:
            await email_service.send_application_received(
                to_email=applicant_email,
                applicant_name=applicant_name,
                course_name=course_name,
                reference_number=reference_number,
                db=db
            )
            logger.info(f"Application received email sent to {applicant_email}")
        except Exception as e:
            logger.error(f"Failed to send application email to {applicant_email}: {e}")

        # Send SMS if phone provided
        if applicant_phone:
            try:
                await sms_service.send_application_received(
                    applicant_phone, applicant_name, course_name, reference_number, db=db
                )
                logger.info(f"Application received SMS sent to {applicant_phone}")
            except Exception as e:
                logger.error(f"Failed to send application SMS to {applicant_phone}: {e}")

        # Notify admins
        await self.notify_admins(
            db,
            "New Course Application",
            f"New application received for {course_name} from {applicant_name}",
            "application",
            "/admin/applications"
        )

    async def send_approval_notifications(
        self,
        db: Session,
        student_email: str,
        student_phone: Optional[str],
        student_name: str,
        course_name: str,
        start_date: str,
        duration: str,
        amount: str,
        currency: str,
        temp_password: str,
        prerequisites: str = "",
        requirements: str = ""
    ):
        # Send email
        try:
            await email_service.send_application_approved(
                to_email=student_email,
                student_name=student_name,
                course_name=course_name,
                start_date=start_date,
                amount=amount,
                currency=currency,
                temp_password=temp_password,
                db=db
            )
            logger.info(f"Application approved email sent to {student_email}")
        except Exception as e:
            logger.error(f"Failed to send approval email to {student_email}: {e}")

        # Send SMS if phone provided
        if student_phone:
            try:
                await sms_service.send_application_approved(
                    student_phone, student_name, course_name, db=db
                )
                await sms_service.send_login_credentials(
                    student_phone, student_name, student_email, temp_password, db=db
                )
                logger.info(f"Approval SMS sent to {student_phone}")
            except Exception as e:
                logger.error(f"Failed to send approval SMS to {student_phone}: {e}")

    async def send_rejection_notifications(
        self,
        db: Session,
        applicant_email: str,
        applicant_phone: Optional[str],
        applicant_name: str,
        course_name: str,
        rejection_reason: str
    ):
        # Send email
        try:
            await email_service.send_application_rejected(
                to_email=applicant_email,
                applicant_name=applicant_name,
                course_name=course_name,
                rejection_reason=rejection_reason,
                db=db
            )
            logger.info(f"Application rejected email sent to {applicant_email}")
        except Exception as e:
            logger.error(f"Failed to send rejection email to {applicant_email}: {e}")

        # Send SMS if phone provided
        if applicant_phone:
            try:
                await sms_service.send_application_rejected(
                    applicant_phone, applicant_name, course_name, db=db
                )
                logger.info(f"Rejection SMS sent to {applicant_phone}")
            except Exception as e:
                logger.error(f"Failed to send rejection SMS to {applicant_phone}: {e}")


notification_service = NotificationService()
