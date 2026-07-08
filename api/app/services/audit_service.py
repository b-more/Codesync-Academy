"""
Audit Logging Service
Tracks all important actions in the system for compliance and debugging
"""
from sqlalchemy.orm import Session
from typing import Optional, Any
from uuid import UUID
from fastapi import Request
import json

from ..models import AuditLog, User


class AuditService:
    """Service for creating audit log entries"""

    # Action constants
    # User actions
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    USER_LOGIN_FAILED = "user.login_failed"
    USER_2FA_ENABLED = "user.2fa_enabled"
    USER_2FA_DISABLED = "user.2fa_disabled"
    USER_PASSWORD_CHANGED = "user.password_changed"
    USER_PASSWORD_RESET = "user.password_reset"
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"
    USER_ACTIVATED = "user.activated"
    USER_DEACTIVATED = "user.deactivated"

    # Course actions
    COURSE_CREATED = "course.created"
    COURSE_UPDATED = "course.updated"
    COURSE_DELETED = "course.deleted"
    COURSE_PUBLISHED = "course.published"
    COURSE_UNPUBLISHED = "course.unpublished"

    # Enrollment actions
    ENROLLMENT_CREATED = "enrollment.created"
    ENROLLMENT_CANCELLED = "enrollment.cancelled"
    ENROLLMENT_COMPLETED = "enrollment.completed"

    # Quiz actions
    QUIZ_CREATED = "quiz.created"
    QUIZ_UPDATED = "quiz.updated"
    QUIZ_DELETED = "quiz.deleted"
    QUIZ_ATTEMPTED = "quiz.attempted"

    # Assignment actions
    ASSIGNMENT_CREATED = "assignment.created"
    ASSIGNMENT_SUBMITTED = "assignment.submitted"
    ASSIGNMENT_GRADED = "assignment.graded"

    # Payment actions
    PAYMENT_INITIATED = "payment.initiated"
    PAYMENT_COMPLETED = "payment.completed"
    PAYMENT_FAILED = "payment.failed"
    PAYMENT_REFUNDED = "payment.refunded"

    # Admin actions
    SETTING_UPDATED = "setting.updated"
    ROLE_ASSIGNED = "role.assigned"
    ROLE_REMOVED = "role.removed"

    def __init__(self, db: Session, request: Optional[Request] = None):
        self.db = db
        self.request = request

    def _get_client_ip(self) -> Optional[str]:
        """Extract client IP from request"""
        if not self.request:
            return None

        # Check for forwarded IP (behind proxy)
        forwarded = self.request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()

        # Check for real IP header
        real_ip = self.request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        # Fallback to client host
        if self.request.client:
            return self.request.client.host

        return None

    def _get_user_agent(self) -> Optional[str]:
        """Extract user agent from request"""
        if not self.request:
            return None
        return self.request.headers.get("User-Agent")

    def log(
        self,
        action: str,
        user_id: Optional[UUID] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[UUID] = None,
        old_values: Optional[dict] = None,
        new_values: Optional[dict] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        """
        Create an audit log entry

        Args:
            action: The action being logged (use class constants)
            user_id: ID of the user performing the action
            entity_type: Type of entity being acted upon (e.g., 'user', 'course')
            entity_id: ID of the entity being acted upon
            old_values: Previous values (for updates)
            new_values: New values (for creates/updates)
            details: Additional context/details
        """
        # Clean sensitive data from values
        if old_values:
            old_values = self._sanitize_values(old_values)
        if new_values:
            new_values = self._sanitize_values(new_values)

        # Add details to new_values if provided
        if details and new_values:
            new_values["_details"] = details
        elif details:
            new_values = {"_details": details}

        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_values=old_values,
            new_values=new_values,
            ip_address=self._get_client_ip(),
            user_agent=self._get_user_agent()
        )

        self.db.add(audit_log)
        self.db.commit()

        return audit_log

    def _sanitize_values(self, values: dict) -> dict:
        """Remove sensitive fields from values"""
        sensitive_fields = {
            "password", "password_hash", "secret", "token",
            "api_key", "two_factor_secret", "backup_codes"
        }

        sanitized = {}
        for key, value in values.items():
            if key.lower() in sensitive_fields:
                sanitized[key] = "[REDACTED]"
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_values(value)
            else:
                # Convert non-serializable types
                try:
                    json.dumps(value)
                    sanitized[key] = value
                except (TypeError, ValueError):
                    sanitized[key] = str(value)

        return sanitized

    # Convenience methods for common actions
    def log_login(self, user: User, success: bool = True):
        """Log a login attempt"""
        action = self.USER_LOGIN if success else self.USER_LOGIN_FAILED
        return self.log(
            action=action,
            user_id=user.id if success else None,
            entity_type="user",
            entity_id=user.id,
            new_values={"email": user.email}
        )

    def log_user_change(
        self,
        action: str,
        user_id: UUID,
        target_user: User,
        old_values: Optional[dict] = None,
        new_values: Optional[dict] = None
    ):
        """Log a user-related change"""
        return self.log(
            action=action,
            user_id=user_id,
            entity_type="user",
            entity_id=target_user.id,
            old_values=old_values,
            new_values=new_values
        )

    def log_course_change(
        self,
        action: str,
        user_id: UUID,
        course_id: UUID,
        course_title: str,
        old_values: Optional[dict] = None,
        new_values: Optional[dict] = None
    ):
        """Log a course-related change"""
        if new_values is None:
            new_values = {}
        new_values["course_title"] = course_title

        return self.log(
            action=action,
            user_id=user_id,
            entity_type="course",
            entity_id=course_id,
            old_values=old_values,
            new_values=new_values
        )

    def log_enrollment_change(
        self,
        action: str,
        user_id: UUID,
        enrollment_id: UUID,
        student_id: UUID,
        course_id: UUID
    ):
        """Log an enrollment-related change"""
        return self.log(
            action=action,
            user_id=user_id,
            entity_type="enrollment",
            entity_id=enrollment_id,
            new_values={
                "student_id": str(student_id),
                "course_id": str(course_id)
            }
        )

    def log_setting_change(
        self,
        user_id: UUID,
        setting_key: str,
        old_value: Optional[str],
        new_value: str
    ):
        """Log a system setting change"""
        return self.log(
            action=self.SETTING_UPDATED,
            user_id=user_id,
            entity_type="setting",
            old_values={"value": old_value} if old_value else None,
            new_values={"key": setting_key, "value": new_value}
        )


def get_audit_service(db: Session, request: Optional[Request] = None) -> AuditService:
    """Factory function to create an AuditService instance"""
    return AuditService(db, request)
