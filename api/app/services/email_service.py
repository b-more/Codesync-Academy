import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from ..config import settings
from .email_templates import EmailTemplates
import logging

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self):
        # Default values from environment/config
        self._default_smtp_host = settings.SMTP_HOST
        self._default_smtp_port = settings.SMTP_PORT
        self._default_username = settings.SMTP_USERNAME
        self._default_password = settings.SMTP_PASSWORD
        self._default_from_name = settings.EMAIL_FROM_NAME
        self._default_from_email = settings.EMAIL_FROM

    def _get_db_settings(self, db):
        """Load email settings from database, falling back to defaults."""
        from ..models import SystemSetting

        settings_map = {}
        try:
            db_settings = db.query(SystemSetting).filter(
                SystemSetting.setting_key.in_([
                    'smtp_host', 'smtp_port', 'smtp_username', 'smtp_password',
                    'email_from_name', 'email_from'
                ])
            ).all()

            for s in db_settings:
                settings_map[s.setting_key] = s.setting_value
        except Exception as e:
            logger.warning(f"Could not load email settings from DB: {e}")

        return {
            'smtp_host': settings_map.get('smtp_host') or self._default_smtp_host,
            'smtp_port': int(settings_map.get('smtp_port') or self._default_smtp_port or 587),
            'username': settings_map.get('smtp_username') or self._default_username,
            'password': settings_map.get('smtp_password') or self._default_password,
            'from_name': settings_map.get('email_from_name') or self._default_from_name,
            'from_email': settings_map.get('email_from') or settings_map.get('smtp_username') or self._default_from_email
        }

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None,
        db=None
    ) -> bool:
        """Send an email with HTML content."""
        # Load settings from DB if db session provided, otherwise use defaults
        if db:
            config = self._get_db_settings(db)
        else:
            config = {
                'smtp_host': self._default_smtp_host,
                'smtp_port': int(self._default_smtp_port or 587),
                'username': self._default_username,
                'password': self._default_password,
                'from_name': self._default_from_name,
                'from_email': self._default_from_email
            }

        if not config['username'] or not config['password']:
            logger.warning("Email configuration not set, skipping email send")
            return False

        try:
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = f"{config['from_name']} <{config['from_email']}>"
            message["To"] = to_email

            if text_content:
                message.attach(MIMEText(text_content, "plain"))
            message.attach(MIMEText(html_content, "html"))

            await aiosmtplib.send(
                message,
                hostname=config['smtp_host'],
                port=config['smtp_port'],
                username=config['username'],
                password=config['password'],
                start_tls=True
            )
            logger.info(f"Email sent successfully to {to_email}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            raise

    # ==================== TEMPLATE-BASED EMAIL METHODS ====================

    async def send_test_email(self, to_email: str, db) -> bool:
        """Send a test email to verify SMTP configuration."""
        subject = "Test Email - CodeSync Academy"
        _, html_content = EmailTemplates.welcome_email("Test User", to_email, "TestPass123")
        # Modify for test
        html_content = html_content.replace("Welcome to CodeSync Academy!", "Email Configuration Test")
        html_content = html_content.replace("We're thrilled to welcome you", "This is a test email to verify your SMTP configuration works correctly")
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_welcome_email(
        self,
        to_email: str,
        student_name: str,
        temp_password: str,
        db=None
    ) -> bool:
        """Send welcome email to new students."""
        subject, html_content = EmailTemplates.welcome_email(student_name, to_email, temp_password)
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_enrollment_confirmation(
        self,
        to_email: str,
        student_name: str,
        course_name: str,
        start_date: str,
        instructor: str = None,
        db=None
    ) -> bool:
        """Send enrollment confirmation email."""
        subject, html_content = EmailTemplates.enrollment_confirmation(
            student_name, course_name, start_date, instructor
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_payment_confirmation(
        self,
        to_email: str,
        student_name: str,
        amount: str,
        currency: str,
        course_name: str,
        payment_method: str,
        transaction_id: str,
        payment_date: str,
        db=None
    ) -> bool:
        """Send payment confirmation/receipt email."""
        subject, html_content = EmailTemplates.payment_confirmation(
            student_name, amount, currency, course_name,
            payment_method, transaction_id, payment_date
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_payment_reminder(
        self,
        to_email: str,
        student_name: str,
        amount: str,
        currency: str,
        course_name: str,
        due_date: str,
        days_overdue: int = 0,
        db=None
    ) -> bool:
        """Send payment reminder email."""
        subject, html_content = EmailTemplates.payment_reminder(
            student_name, amount, currency, course_name, due_date, days_overdue
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_password_reset(
        self,
        to_email: str,
        user_name: str,
        reset_link: str,
        expires_in: str = "1 hour",
        db=None
    ) -> bool:
        """Send password reset email."""
        subject, html_content = EmailTemplates.password_reset(user_name, reset_link, expires_in)
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_course_completed(
        self,
        to_email: str,
        student_name: str,
        course_name: str,
        completion_date: str,
        certificate_url: str,
        grade: str = None,
        db=None
    ) -> bool:
        """Send course completion congratulations email."""
        subject, html_content = EmailTemplates.course_completed(
            student_name, course_name, completion_date, certificate_url, grade
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_application_received(
        self,
        to_email: str,
        applicant_name: str,
        course_name: str,
        reference_number: str,
        db=None
    ) -> bool:
        """Send application received confirmation."""
        subject, html_content = EmailTemplates.application_received(
            applicant_name, course_name, reference_number
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_application_approved(
        self,
        to_email: str,
        student_name: str,
        course_name: str,
        start_date: str,
        amount: str,
        currency: str,
        temp_password: str,
        db=None
    ) -> bool:
        """Send application approved email with credentials."""
        subject, html_content = EmailTemplates.application_approved(
            student_name, course_name, start_date, amount, currency, to_email, temp_password
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_application_rejected(
        self,
        to_email: str,
        applicant_name: str,
        course_name: str,
        rejection_reason: str,
        db=None
    ) -> bool:
        """Send application rejected email."""
        subject, html_content = EmailTemplates.application_rejected(
            applicant_name, course_name, rejection_reason
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_lesson_reminder(
        self,
        to_email: str,
        student_name: str,
        course_name: str,
        days_inactive: int,
        db=None
    ) -> bool:
        """Send engagement reminder for inactive students."""
        subject, html_content = EmailTemplates.lesson_reminder(
            student_name, course_name, days_inactive
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_badge_earned(
        self,
        to_email: str,
        student_name: str,
        badge_name: str,
        badge_description: str,
        xp_reward: int,
        db=None
    ) -> bool:
        """Send badge earned notification."""
        subject, html_content = EmailTemplates.badge_earned(
            student_name, badge_name, badge_description, xp_reward
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_two_factor_code(
        self,
        to_email: str,
        user_name: str,
        code: str,
        expires_in: str = "10 minutes",
        db=None
    ) -> bool:
        """Send two-factor authentication code email."""
        subject, html_content = EmailTemplates.two_factor_code(
            user_name, code, expires_in
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_job_applicant_welcome(
        self,
        to_email: str,
        applicant_name: str,
        db=None
    ) -> bool:
        """Send welcome email to new job applicant."""
        subject, html_content = EmailTemplates.job_applicant_welcome(
            applicant_name, to_email
        )
        return await self.send_email(to_email, subject, html_content, db=db)

    async def send_job_application_submitted(
        self,
        to_email: str,
        applicant_name: str,
        position_title: str,
        department: str,
        db=None
    ) -> bool:
        """Send confirmation when job application is submitted."""
        subject, html_content = EmailTemplates.job_application_submitted(
            applicant_name, position_title, department
        )
        return await self.send_email(to_email, subject, html_content, db=db)


# Singleton instance
email_service = EmailService()
