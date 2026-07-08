"""
Professional Email Templates for CodeSync Academy
Corporate Colors:
- Primary Navy: #1a2744
- Teal: #14b8a6, #0d9488
- Blue: #2563eb
- Cyan: #06b6d4
- Success Green: #10b981
- Warning Amber: #f59e0b
- Purple: #8b5cf6
"""

from typing import Optional
from datetime import datetime


class EmailTemplates:
    """Professional email templates with corporate branding."""

    # Base URL for assets (should be configured in production)
    LOGO_URL = "https://codesyncacademy.com/static/logo.png"
    WEBSITE_URL = "https://codesyncacademy.com"
    STUDENT_PORTAL_URL = "https://portal.codesyncacademy.com"
    SUPPORT_EMAIL = "support@codesyncacademy.com"
    PHONE = "+260 97X XXX XXX"
    ADDRESS = "Room 504, 5th Floor, Kulima Tower Building, Katunjila Road, Lusaka, Zambia"

    @staticmethod
    def _base_template(content: str, preview_text: str = "") -> str:
        """Base email template with header, footer, and corporate styling."""
        year = datetime.now().year
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="X-UA-Compatible" content="IE=edge">
    <title>CodeSync Academy</title>
    <!--[if mso]>
    <noscript>
        <xml>
            <o:OfficeDocumentSettings>
                <o:PixelsPerInch>96</o:PixelsPerInch>
            </o:OfficeDocumentSettings>
        </xml>
    </noscript>
    <![endif]-->
    <style>
        /* Reset styles */
        body, table, td, p, a, li, blockquote {{
            -webkit-text-size-adjust: 100%;
            -ms-text-size-adjust: 100%;
        }}
        table, td {{
            mso-table-lspace: 0pt;
            mso-table-rspace: 0pt;
        }}
        img {{
            -ms-interpolation-mode: bicubic;
            border: 0;
            height: auto;
            line-height: 100%;
            outline: none;
            text-decoration: none;
        }}
        body {{
            margin: 0 !important;
            padding: 0 !important;
            background-color: #f1f5f9;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }}
        .email-container {{
            max-width: 600px;
            margin: 0 auto;
            background-color: #ffffff;
        }}
        .btn {{
            display: inline-block;
            padding: 14px 32px;
            font-size: 16px;
            font-weight: 600;
            text-decoration: none;
            border-radius: 8px;
            text-align: center;
        }}
        .btn-primary {{
            background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%);
            color: #ffffff !important;
        }}
        .btn-secondary {{
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            color: #ffffff !important;
        }}
        @media screen and (max-width: 600px) {{
            .email-container {{
                width: 100% !important;
            }}
            .mobile-padding {{
                padding-left: 20px !important;
                padding-right: 20px !important;
            }}
        }}
    </style>
</head>
<body style="margin: 0; padding: 0; background-color: #f1f5f9;">
    <!-- Preview Text -->
    <div style="display: none; max-height: 0px; overflow: hidden;">
        {preview_text}
    </div>

    <!-- Email Container -->
    <table role="presentation" cellspacing="0" cellpadding="0" border="0" width="100%" style="background-color: #f1f5f9;">
        <tr>
            <td style="padding: 20px 0;">
                <table role="presentation" cellspacing="0" cellpadding="0" border="0" width="600" class="email-container" style="margin: 0 auto; background-color: #ffffff; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);">

                    <!-- Header with Logo -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #1a2744 0%, #2563eb 50%, #06b6d4 100%); padding: 32px 40px; text-align: center;">
                            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                                <tr>
                                    <td style="text-align: center;">
                                        <!-- Logo Text (fallback for when images don't load) -->
                                        <h1 style="margin: 0; font-size: 28px; font-weight: 800; color: #ffffff; letter-spacing: -0.5px;">
                                            <span style="color: #14b8a6;">Code</span><span style="color: #ffffff;">Sync</span>
                                        </h1>
                                        <p style="margin: 8px 0 0 0; font-size: 12px; color: rgba(255,255,255,0.8); text-transform: uppercase; letter-spacing: 2px;">
                                            Academy
                                        </p>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>

                    <!-- Main Content -->
                    <tr>
                        <td class="mobile-padding" style="padding: 40px;">
                            {content}
                        </td>
                    </tr>

                    <!-- Footer -->
                    <tr>
                        <td style="background-color: #1a2744; padding: 32px 40px;">
                            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                                <tr>
                                    <td style="text-align: center; padding-bottom: 20px;">
                                        <p style="margin: 0; font-size: 14px; color: #94a3b8;">
                                            Transforming Zambia's Digital Future
                                        </p>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="text-align: center; padding-bottom: 16px;">
                                        <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto;">
                                            <tr>
                                                <td style="padding: 0 8px;">
                                                    <a href="{EmailTemplates.WEBSITE_URL}" style="color: #14b8a6; text-decoration: none; font-size: 13px;">Website</a>
                                                </td>
                                                <td style="color: #475569;">|</td>
                                                <td style="padding: 0 8px;">
                                                    <a href="{EmailTemplates.STUDENT_PORTAL_URL}" style="color: #14b8a6; text-decoration: none; font-size: 13px;">Student Portal</a>
                                                </td>
                                                <td style="color: #475569;">|</td>
                                                <td style="padding: 0 8px;">
                                                    <a href="mailto:{EmailTemplates.SUPPORT_EMAIL}" style="color: #14b8a6; text-decoration: none; font-size: 13px;">Support</a>
                                                </td>
                                            </tr>
                                        </table>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="text-align: center; border-top: 1px solid #334155; padding-top: 20px;">
                                        <p style="margin: 0 0 8px 0; font-size: 12px; color: #64748b;">
                                            {EmailTemplates.ADDRESS}
                                        </p>
                                        <p style="margin: 0; font-size: 12px; color: #64748b;">
                                            &copy; {year} CodeSync Academy. All rights reserved.
                                        </p>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>

                </table>
            </td>
        </tr>
    </table>
</body>
</html>'''

    @staticmethod
    def welcome_email(student_name: str, email: str, temp_password: str) -> tuple:
        """Welcome email for new students."""
        subject = "Welcome to CodeSync Academy!"
        content = f'''
            <h2 style="margin: 0 0 24px 0; font-size: 24px; font-weight: 700; color: #1a2744;">
                Welcome to CodeSync Academy! 🎉
            </h2>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{student_name}</strong>,
            </p>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                We're thrilled to welcome you to the CodeSync Academy family! Your journey to transforming your digital skills starts now.
            </p>

            <!-- Credentials Box -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #1a2744 0%, #334155 100%); border-radius: 12px; padding: 24px;">
                        <h3 style="margin: 0 0 16px 0; font-size: 16px; color: #14b8a6; text-transform: uppercase; letter-spacing: 1px;">
                            Your Login Credentials
                        </h3>
                        <table role="presentation" cellspacing="0" cellpadding="0" border="0">
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px; width: 120px;">Email:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; font-weight: 600;">{email}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px;">Password:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; font-weight: 600; font-family: monospace; background: #0f172a; padding: 8px 12px; border-radius: 6px;">{temp_password}</td>
                            </tr>
                        </table>
                        <p style="margin: 16px 0 0 0; font-size: 13px; color: #f59e0b;">
                            ⚠️ Please change your password after your first login.
                        </p>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Click the button below to access your student portal and start learning:
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto 32px auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Access Student Portal →
                        </a>
                    </td>
                </tr>
            </table>

            <p style="margin: 0; font-size: 16px; color: #475569; line-height: 1.6;">
                If you have any questions, our support team is here to help at <a href="mailto:{EmailTemplates.SUPPORT_EMAIL}" style="color: #14b8a6;">{EmailTemplates.SUPPORT_EMAIL}</a>
            </p>
        '''
        return subject, EmailTemplates._base_template(content, "Welcome to CodeSync Academy! Your learning journey begins now.")

    @staticmethod
    def enrollment_confirmation(student_name: str, course_name: str, start_date: str, instructor: str = None) -> tuple:
        """Enrollment confirmation email."""
        subject = f"Enrollment Confirmed: {course_name}"
        instructor_line = f'<tr><td style="padding: 8px 0; color: #64748b; font-size: 14px;">Instructor:</td><td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{instructor}</td></tr>' if instructor else ''

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #d1fae5; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">✓</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #059669;">
                    Enrollment Confirmed!
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{student_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Great news! You have been successfully enrolled in your course. Here are your enrollment details:
            </p>

            <!-- Course Details Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #f8fafc; border: 2px solid #e2e8f0; border-radius: 12px; padding: 24px;">
                        <h3 style="margin: 0 0 16px 0; font-size: 18px; color: #1a2744; border-bottom: 2px solid #14b8a6; padding-bottom: 12px;">
                            📚 Course Details
                        </h3>
                        <table role="presentation" cellspacing="0" cellpadding="0" border="0" width="100%">
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px; width: 120px;">Course:</td>
                                <td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{course_name}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px;">Start Date:</td>
                                <td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{start_date}</td>
                            </tr>
                            {instructor_line}
                        </table>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                You can now access all course materials through your student portal. Start learning today!
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto 32px auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}/my-courses" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Start Learning →
                        </a>
                    </td>
                </tr>
            </table>
        '''
        return subject, EmailTemplates._base_template(content, f"You're enrolled in {course_name}! Start your learning journey.")

    @staticmethod
    def payment_confirmation(
        student_name: str,
        amount: str,
        currency: str,
        course_name: str,
        payment_method: str,
        transaction_id: str,
        payment_date: str
    ) -> tuple:
        """Payment confirmation email with receipt."""
        subject = f"Payment Received - {currency} {amount}"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #d1fae5; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">💳</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #059669;">
                    Payment Successful!
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{student_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Thank you for your payment. Your transaction has been processed successfully.
            </p>

            <!-- Receipt Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #1a2744 0%, #334155 100%); border-radius: 12px; padding: 24px;">
                        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                            <tr>
                                <td colspan="2" style="text-align: center; padding-bottom: 16px; border-bottom: 1px solid #475569;">
                                    <p style="margin: 0; font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 1px;">Payment Receipt</p>
                                    <p style="margin: 8px 0 0 0; font-size: 32px; font-weight: 700; color: #14b8a6;">{currency} {amount}</p>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 16px 0 8px 0; color: #94a3b8; font-size: 14px;">Transaction ID:</td>
                                <td style="padding: 16px 0 8px 0; color: #ffffff; font-size: 14px; text-align: right; font-family: monospace;">{transaction_id}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px;">Date:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; text-align: right;">{payment_date}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px;">Course:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; text-align: right;">{course_name}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px;">Payment Method:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; text-align: right;">{payment_method}</td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 16px 0; font-size: 14px; color: #64748b; line-height: 1.6; text-align: center;">
                Keep this email for your records. A copy has been saved to your account.
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}/payments" class="btn btn-secondary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #ffffff;">
                            View Payment History
                        </a>
                    </td>
                </tr>
            </table>
        '''
        return subject, EmailTemplates._base_template(content, f"Payment of {currency} {amount} received for {course_name}")

    @staticmethod
    def payment_reminder(
        student_name: str,
        amount: str,
        currency: str,
        course_name: str,
        due_date: str,
        days_overdue: int = 0
    ) -> tuple:
        """Payment reminder email."""
        is_overdue = days_overdue > 0
        subject = f"{'OVERDUE: ' if is_overdue else ''}Payment Reminder - {course_name}"

        urgency_color = "#dc2626" if is_overdue else "#f59e0b"
        urgency_bg = "#fef2f2" if is_overdue else "#fffbeb"
        urgency_icon = "⚠️" if is_overdue else "🔔"
        urgency_text = f"Your payment is {days_overdue} days overdue" if is_overdue else "Payment due soon"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: {urgency_bg}; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">{urgency_icon}</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: {urgency_color};">
                    Payment Reminder
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{student_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                This is a friendly reminder about your pending payment for <strong>{course_name}</strong>.
            </p>

            <!-- Payment Details Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: {urgency_bg}; border: 2px solid {urgency_color}; border-radius: 12px; padding: 24px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 14px; color: #64748b;">{urgency_text}</p>
                        <p style="margin: 0 0 16px 0; font-size: 36px; font-weight: 700; color: {urgency_color};">{currency} {amount}</p>
                        <p style="margin: 0; font-size: 14px; color: #64748b;">Due Date: <strong>{due_date}</strong></p>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Please complete your payment to continue accessing course materials without interruption.
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto 24px auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}/payments/make" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Make Payment Now →
                        </a>
                    </td>
                </tr>
            </table>

            <p style="margin: 0; font-size: 14px; color: #64748b; line-height: 1.6;">
                Need help? Contact us at <a href="mailto:{EmailTemplates.SUPPORT_EMAIL}" style="color: #14b8a6;">{EmailTemplates.SUPPORT_EMAIL}</a>
            </p>
        '''
        return subject, EmailTemplates._base_template(content, f"Payment reminder: {currency} {amount} due for {course_name}")

    @staticmethod
    def password_reset(user_name: str, reset_link: str, expires_in: str = "1 hour") -> tuple:
        """Password reset email."""
        subject = "Reset Your Password - CodeSync Academy"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #dbeafe; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">🔐</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #1a2744;">
                    Password Reset Request
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{user_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                We received a request to reset your password. Click the button below to create a new password:
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto 24px auto;">
                <tr>
                    <td>
                        <a href="{reset_link}" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Reset Password →
                        </a>
                    </td>
                </tr>
            </table>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #fef3c7; border-radius: 8px; padding: 16px;">
                        <p style="margin: 0; font-size: 14px; color: #92400e;">
                            ⏰ This link will expire in <strong>{expires_in}</strong>.
                        </p>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 16px 0; font-size: 14px; color: #64748b; line-height: 1.6;">
                If you didn't request this password reset, please ignore this email or contact support if you have concerns.
            </p>

            <p style="margin: 0; font-size: 12px; color: #94a3b8; line-height: 1.6;">
                For security, this request was received from a web browser. If this wasn't you, please secure your account immediately.
            </p>
        '''
        return subject, EmailTemplates._base_template(content, "Reset your CodeSync Academy password")

    @staticmethod
    def course_completed(student_name: str, course_name: str, completion_date: str, certificate_url: str, grade: str = None) -> tuple:
        """Course completion congratulations email."""
        subject = f"🎉 Congratulations! You've Completed {course_name}"
        grade_line = f'<p style="margin: 8px 0 0 0; font-size: 18px; color: #f59e0b;">Final Grade: <strong>{grade}</strong></p>' if grade else ''

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%); border-radius: 50%; padding: 20px; margin-bottom: 16px;">
                    <span style="font-size: 40px;">🎓</span>
                </div>
                <h2 style="margin: 0; font-size: 28px; font-weight: 700; color: #1a2744;">
                    Congratulations, {student_name}!
                </h2>
            </div>

            <p style="margin: 0 0 24px 0; font-size: 18px; color: #475569; line-height: 1.6; text-align: center;">
                You have successfully completed
            </p>

            <!-- Certificate Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #1a2744 0%, #334155 100%); border-radius: 12px; padding: 32px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 14px; color: #14b8a6; text-transform: uppercase; letter-spacing: 2px;">Certificate of Completion</p>
                        <h3 style="margin: 0; font-size: 24px; color: #ffffff; font-weight: 700;">{course_name}</h3>
                        {grade_line}
                        <p style="margin: 16px 0 0 0; font-size: 14px; color: #94a3b8;">Completed on {completion_date}</p>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6; text-align: center;">
                Your hard work and dedication have paid off! Your certificate is ready to download.
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto 24px auto;">
                <tr>
                    <td style="padding-right: 12px;">
                        <a href="{certificate_url}" class="btn btn-primary" style="display: inline-block; padding: 14px 24px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: #ffffff;">
                            🏆 Download Certificate
                        </a>
                    </td>
                    <td>
                        <a href="{EmailTemplates.WEBSITE_URL}/courses" class="btn btn-secondary" style="display: inline-block; padding: 14px 24px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #ffffff;">
                            Explore More Courses
                        </a>
                    </td>
                </tr>
            </table>

            <p style="margin: 0; font-size: 14px; color: #64748b; line-height: 1.6; text-align: center;">
                Share your achievement on LinkedIn and showcase your new skills!
            </p>
        '''
        return subject, EmailTemplates._base_template(content, f"You've completed {course_name}! Download your certificate.")

    @staticmethod
    def application_received(applicant_name: str, course_name: str, reference_number: str) -> tuple:
        """Application received confirmation."""
        subject = f"Application Received - {course_name}"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #dbeafe; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">📋</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #2563eb;">
                    Application Received
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{applicant_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Thank you for applying to <strong>{course_name}</strong> at CodeSync Academy. We have received your application and it is now being reviewed.
            </p>

            <!-- Reference Number Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #f8fafc; border: 2px solid #e2e8f0; border-radius: 12px; padding: 24px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 14px; color: #64748b;">Your Reference Number</p>
                        <p style="margin: 0; font-size: 28px; font-weight: 700; color: #1a2744; font-family: monospace; letter-spacing: 2px;">{reference_number}</p>
                        <p style="margin: 12px 0 0 0; font-size: 12px; color: #94a3b8;">Please keep this for your records</p>
                    </td>
                </tr>
            </table>

            <h3 style="margin: 24px 0 16px 0; font-size: 16px; color: #1a2744;">What happens next?</h3>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                    <td style="padding: 8px 0; vertical-align: top; width: 30px;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">1</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">Our admissions team will review your application within 48 hours.</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">2</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">You will receive an email notification with the decision.</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">3</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">If approved, you'll receive login credentials and payment instructions.</td>
                </tr>
            </table>

            <p style="margin: 24px 0 0 0; font-size: 14px; color: #64748b; line-height: 1.6;">
                Questions? Contact us at <a href="mailto:{EmailTemplates.SUPPORT_EMAIL}" style="color: #14b8a6;">{EmailTemplates.SUPPORT_EMAIL}</a>
            </p>
        '''
        return subject, EmailTemplates._base_template(content, f"We've received your application for {course_name}")

    @staticmethod
    def application_approved(
        student_name: str,
        course_name: str,
        start_date: str,
        amount: str,
        currency: str,
        email: str,
        temp_password: str
    ) -> tuple:
        """Application approved email."""
        subject = f"🎉 Congratulations! Application Approved - {course_name}"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #d1fae5; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">🎉</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #059669;">
                    Application Approved!
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{student_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Congratulations! Your application to <strong>{course_name}</strong> has been <span style="color: #059669; font-weight: 600;">approved</span>. Welcome to the CodeSync Academy family!
            </p>

            <!-- Course Details -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #f8fafc; border-radius: 12px; padding: 24px;">
                        <h3 style="margin: 0 0 16px 0; font-size: 16px; color: #1a2744; border-bottom: 2px solid #14b8a6; padding-bottom: 12px;">
                            📚 Course Details
                        </h3>
                        <table role="presentation" cellspacing="0" cellpadding="0" border="0" width="100%">
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px; width: 120px;">Course:</td>
                                <td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{course_name}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px;">Start Date:</td>
                                <td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{start_date}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px;">Course Fee:</td>
                                <td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{currency} {amount}</td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>

            <!-- Login Credentials -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #1a2744 0%, #334155 100%); border-radius: 12px; padding: 24px;">
                        <h3 style="margin: 0 0 16px 0; font-size: 16px; color: #14b8a6; text-transform: uppercase; letter-spacing: 1px;">
                            🔐 Your Login Credentials
                        </h3>
                        <table role="presentation" cellspacing="0" cellpadding="0" border="0">
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px; width: 100px;">Portal:</td>
                                <td style="padding: 8px 0; color: #14b8a6; font-size: 14px;"><a href="{EmailTemplates.STUDENT_PORTAL_URL}" style="color: #14b8a6;">{EmailTemplates.STUDENT_PORTAL_URL}</a></td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px;">Email:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; font-weight: 600;">{email}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #94a3b8; font-size: 14px;">Password:</td>
                                <td style="padding: 8px 0; color: #ffffff; font-size: 14px; font-weight: 600; font-family: monospace; background: #0f172a; padding: 8px 12px; border-radius: 6px;">{temp_password}</td>
                            </tr>
                        </table>
                        <p style="margin: 16px 0 0 0; font-size: 13px; color: #f59e0b;">
                            ⚠️ You will be required to change your password upon first login.
                        </p>
                    </td>
                </tr>
            </table>

            <h3 style="margin: 24px 0 16px 0; font-size: 16px; color: #1a2744;">Next Steps:</h3>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                    <td style="padding: 8px 0; vertical-align: top; width: 30px;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">1</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">Complete your payment of {currency} {amount}</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">2</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">Log in to the student portal and change your password</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">3</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">Set up two-factor authentication for security</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">4</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;">Start your learning journey!</td>
                </tr>
            </table>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 32px auto 0 auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Access Student Portal →
                        </a>
                    </td>
                </tr>
            </table>
        '''
        return subject, EmailTemplates._base_template(content, f"Your application to {course_name} has been approved!")

    @staticmethod
    def application_rejected(applicant_name: str, course_name: str, reason: str) -> tuple:
        """Application rejected email."""
        subject = f"Application Update - {course_name}"

        content = f'''
            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{applicant_name}</strong>,
            </p>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Thank you for your interest in <strong>{course_name}</strong> at CodeSync Academy.
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                After careful review of your application, we regret to inform you that we are unable to accept your application at this time.
            </p>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #fef2f2; border-left: 4px solid #dc2626; border-radius: 0 8px 8px 0; padding: 16px 20px;">
                        <p style="margin: 0 0 8px 0; font-size: 14px; color: #991b1b; font-weight: 600;">Reason:</p>
                        <p style="margin: 0; font-size: 14px; color: #7f1d1d;">{reason}</p>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                If you believe this decision was made in error or would like to discuss your application further, please don't hesitate to contact us.
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                We encourage you to explore our other courses or consider reapplying in the future.
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.WEBSITE_URL}/courses" class="btn btn-secondary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #ffffff;">
                            Browse Other Courses
                        </a>
                    </td>
                </tr>
            </table>
        '''
        return subject, EmailTemplates._base_template(content, f"Update on your application for {course_name}")

    @staticmethod
    def lesson_reminder(student_name: str, course_name: str, days_inactive: int) -> tuple:
        """Engagement reminder for inactive students."""
        subject = f"We miss you! Continue learning {course_name}"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <span style="font-size: 48px;">👋</span>
                <h2 style="margin: 16px 0 0 0; font-size: 24px; font-weight: 700; color: #1a2744;">
                    We Miss You, {student_name}!
                </h2>
            </div>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6; text-align: center;">
                It's been <strong style="color: #f59e0b;">{days_inactive} days</strong> since your last lesson in <strong>{course_name}</strong>.
            </p>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%); border-radius: 12px; padding: 24px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 14px; color: #92400e;">Don't lose your progress!</p>
                        <p style="margin: 0; font-size: 16px; color: #78350f;">
                            Just <strong>15 minutes</strong> of learning today can make a big difference.
                        </p>
                    </td>
                </tr>
            </table>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 32px auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}/my-courses" class="btn btn-primary" style="display: inline-block; padding: 16px 40px; font-size: 18px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Continue Learning →
                        </a>
                    </td>
                </tr>
            </table>

            <p style="margin: 0; font-size: 14px; color: #64748b; line-height: 1.6; text-align: center;">
                Your learning streak is waiting for you! 🔥
            </p>
        '''
        return subject, EmailTemplates._base_template(content, f"Continue your {course_name} journey - we miss you!")

    @staticmethod
    def badge_earned(student_name: str, badge_name: str, badge_description: str, xp_reward: int) -> tuple:
        """Badge earned notification."""
        subject = f"🏆 You've earned: {badge_name}!"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: linear-gradient(135deg, #a78bfa 0%, #8b5cf6 100%); border-radius: 50%; padding: 24px; margin-bottom: 16px;">
                    <span style="font-size: 48px;">🏆</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #7c3aed;">
                    New Badge Unlocked!
                </h2>
            </div>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6; text-align: center;">
                Congratulations <strong>{student_name}</strong>! You've earned a new badge for your achievements.
            </p>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #f3e8ff 0%, #ede9fe 100%); border: 2px solid #8b5cf6; border-radius: 16px; padding: 32px; text-align: center;">
                        <h3 style="margin: 0 0 12px 0; font-size: 24px; color: #7c3aed; font-weight: 700;">{badge_name}</h3>
                        <p style="margin: 0 0 16px 0; font-size: 16px; color: #6b7280;">{badge_description}</p>
                        <div style="display: inline-block; background: #7c3aed; color: white; padding: 8px 20px; border-radius: 20px; font-weight: 600;">
                            +{xp_reward} XP
                        </div>
                    </td>
                </tr>
            </table>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6; text-align: center;">
                Keep up the great work! Unlock more badges by completing lessons and challenges.
            </p>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 0 auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.STUDENT_PORTAL_URL}/achievements" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%); color: #ffffff;">
                            View All Badges →
                        </a>
                    </td>
                </tr>
            </table>
        '''
        return subject, EmailTemplates._base_template(content, f"You've earned the {badge_name} badge! +{xp_reward} XP")

    @staticmethod
    def two_factor_code(user_name: str, code: str, expires_in: str = "10 minutes") -> tuple:
        """Two-factor authentication code email."""
        subject = "Your Login Verification Code - CodeSync Academy"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #dbeafe; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">🔒</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #1a2744;">
                    Verification Code
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{user_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Use the following code to complete your login:
            </p>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #f8fafc; border: 2px solid #e2e8f0; border-radius: 12px; padding: 32px; text-align: center;">
                        <p style="margin: 0 0 16px 0; font-size: 40px; font-weight: 700; color: #1a2744; letter-spacing: 8px; font-family: monospace;">{code}</p>
                        <p style="margin: 0; font-size: 14px; color: #64748b;">
                            This code expires in <strong>{expires_in}</strong>
                        </p>
                    </td>
                </tr>
            </table>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #fef3c7; border-radius: 8px; padding: 16px;">
                        <p style="margin: 0; font-size: 14px; color: #92400e;">
                            ⚠️ If you didn't request this code, please ignore this email and ensure your account is secure.
                        </p>
                    </td>
                </tr>
            </table>
        '''
        return subject, EmailTemplates._base_template(content, f"Your verification code is {code}")

    @staticmethod
    def job_applicant_welcome(applicant_name: str, email: str) -> tuple:
        """Welcome email for new job applicant registration."""
        subject = "Welcome to CodeSync Academy Careers Portal!"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: linear-gradient(135deg, #d1fae5 0%, #a7f3d0 100%); border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">👋</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #059669;">
                    Welcome to Our Careers Portal!
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{applicant_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Thank you for creating an account on the CodeSync Academy Careers Portal. We're excited to have you join our talent community!
            </p>

            <!-- Account Info Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #f8fafc; border: 2px solid #e2e8f0; border-radius: 12px; padding: 24px;">
                        <h3 style="margin: 0 0 16px 0; font-size: 16px; color: #1a2744; border-bottom: 2px solid #14b8a6; padding-bottom: 12px;">
                            🔐 Your Account Details
                        </h3>
                        <table role="presentation" cellspacing="0" cellpadding="0" border="0" width="100%">
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px; width: 100px;">Email:</td>
                                <td style="padding: 8px 0; color: #1a2744; font-size: 14px; font-weight: 600;">{email}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; color: #64748b; font-size: 14px;">Status:</td>
                                <td style="padding: 8px 0; color: #059669; font-size: 14px; font-weight: 600;">Active</td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>

            <h3 style="margin: 24px 0 16px 0; font-size: 16px; color: #1a2744;">Complete Your Profile</h3>
            <p style="margin: 0 0 16px 0; font-size: 14px; color: #475569; line-height: 1.6;">
                To apply for positions, please complete your profile by uploading:
            </p>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                    <td style="padding: 6px 0; vertical-align: top; width: 24px;">
                        <span style="color: #14b8a6;">✓</span>
                    </td>
                    <td style="padding: 6px 0 6px 8px; color: #475569; font-size: 14px;">Your CV / Resume (Required)</td>
                </tr>
                <tr>
                    <td style="padding: 6px 0; vertical-align: top;">
                        <span style="color: #14b8a6;">✓</span>
                    </td>
                    <td style="padding: 6px 0 6px 8px; color: #475569; font-size: 14px;">Copy of NRC (National Registration Card)</td>
                </tr>
                <tr>
                    <td style="padding: 6px 0; vertical-align: top;">
                        <span style="color: #14b8a6;">✓</span>
                    </td>
                    <td style="padding: 6px 0 6px 8px; color: #475569; font-size: 14px;">Grade 12 Results / Certificate</td>
                </tr>
                <tr>
                    <td style="padding: 6px 0; vertical-align: top;">
                        <span style="color: #14b8a6;">✓</span>
                    </td>
                    <td style="padding: 6px 0 6px 8px; color: #475569; font-size: 14px;">Qualifications / Professional Certificates</td>
                </tr>
                <tr>
                    <td style="padding: 6px 0; vertical-align: top;">
                        <span style="color: #14b8a6;">✓</span>
                    </td>
                    <td style="padding: 6px 0 6px 8px; color: #475569; font-size: 14px;">Cover Letter (Optional)</td>
                </tr>
            </table>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 32px auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.WEBSITE_URL}/careers/dashboard" class="btn btn-primary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%); color: #ffffff;">
                            Complete My Profile →
                        </a>
                    </td>
                </tr>
            </table>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: #eff6ff; border-left: 4px solid #2563eb; border-radius: 0 8px 8px 0; padding: 16px 20px;">
                        <p style="margin: 0; font-size: 14px; color: #1e40af;">
                            💡 <strong>Tip:</strong> Once your profile is complete, you can apply to any open position with just one click!
                        </p>
                    </td>
                </tr>
            </table>

            <p style="margin: 0; font-size: 14px; color: #64748b; line-height: 1.6;">
                If you have any questions, feel free to contact us at <a href="mailto:{EmailTemplates.SUPPORT_EMAIL}" style="color: #14b8a6;">{EmailTemplates.SUPPORT_EMAIL}</a>
            </p>
        '''
        return subject, EmailTemplates._base_template(content, "Welcome to CodeSync Academy Careers - Complete your profile to apply for jobs")

    @staticmethod
    def job_application_submitted(applicant_name: str, position_title: str, department: str) -> tuple:
        """Email sent when a job application is submitted."""
        subject = f"Application Submitted: {position_title}"

        content = f'''
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; background: #dbeafe; border-radius: 50%; padding: 16px; margin-bottom: 16px;">
                    <span style="font-size: 32px;">📨</span>
                </div>
                <h2 style="margin: 0; font-size: 24px; font-weight: 700; color: #2563eb;">
                    Application Submitted!
                </h2>
            </div>

            <p style="margin: 0 0 16px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Dear <strong>{applicant_name}</strong>,
            </p>

            <p style="margin: 0 0 24px 0; font-size: 16px; color: #475569; line-height: 1.6;">
                Thank you for applying! Your application has been successfully submitted and is now under review.
            </p>

            <!-- Position Card -->
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
                <tr>
                    <td style="background: linear-gradient(135deg, #1a2744 0%, #334155 100%); border-radius: 12px; padding: 24px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 1px;">Position Applied For</p>
                        <h3 style="margin: 0 0 8px 0; font-size: 22px; color: #ffffff; font-weight: 700;">{position_title}</h3>
                        <p style="margin: 0; font-size: 14px; color: #14b8a6;">{department}</p>
                    </td>
                </tr>
            </table>

            <h3 style="margin: 24px 0 16px 0; font-size: 16px; color: #1a2744;">What's Next?</h3>

            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                    <td style="padding: 8px 0; vertical-align: top; width: 30px;">
                        <span style="display: inline-block; background: #14b8a6; color: white; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">1</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;"><strong>Application Review</strong> - Our HR team will review your application within 5-7 business days.</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #e2e8f0; color: #64748b; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">2</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;"><strong>Shortlisting</strong> - If shortlisted, you'll receive an email invitation for an interview.</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #e2e8f0; color: #64748b; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">3</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;"><strong>Interview</strong> - Meet with our team to discuss the role and your experience.</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; vertical-align: top;">
                        <span style="display: inline-block; background: #e2e8f0; color: #64748b; border-radius: 50%; width: 24px; height: 24px; text-align: center; line-height: 24px; font-size: 12px; font-weight: 600;">4</span>
                    </td>
                    <td style="padding: 8px 0 8px 12px; color: #475569; font-size: 14px;"><strong>Decision</strong> - We'll notify you of the outcome via email.</td>
                </tr>
            </table>

            <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin: 32px auto;">
                <tr>
                    <td>
                        <a href="{EmailTemplates.WEBSITE_URL}/careers/dashboard" class="btn btn-secondary" style="display: inline-block; padding: 14px 32px; font-size: 16px; font-weight: 600; text-decoration: none; border-radius: 8px; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #ffffff;">
                            View My Applications
                        </a>
                    </td>
                </tr>
            </table>

            <p style="margin: 0; font-size: 14px; color: #64748b; line-height: 1.6;">
                We appreciate your interest in joining CodeSync Academy. Good luck!
            </p>
        '''
        return subject, EmailTemplates._base_template(content, f"Your application for {position_title} has been submitted")


# Create singleton instance
email_templates = EmailTemplates()
