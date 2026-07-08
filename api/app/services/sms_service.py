import httpx
from typing import Optional
from ..config import settings
import logging

logger = logging.getLogger(__name__)


class SMSService:
    def __init__(self):
        # Default values from environment/config
        self._default_api_url = settings.SMS_API_URL
        self._default_username = settings.SMS_USERNAME
        self._default_password = settings.SMS_PASSWORD
        self._default_shortcode = settings.SMS_SHORTCODE
        self._default_sender_id = settings.SMS_SENDER_ID
        self._default_api_key = settings.SMS_API_KEY

    def _get_db_settings(self, db):
        """Load SMS settings from database, falling back to defaults."""
        from ..models import SystemSetting

        settings_map = {}
        try:
            db_settings = db.query(SystemSetting).filter(
                SystemSetting.setting_key.in_([
                    'sms_api_url', 'sms_username', 'sms_password',
                    'sms_shortcode', 'sms_sender_id', 'sms_api_key'
                ])
            ).all()

            for s in db_settings:
                settings_map[s.setting_key] = s.setting_value
        except Exception as e:
            logger.warning(f"Could not load SMS settings from DB: {e}")

        return {
            'api_url': settings_map.get('sms_api_url') or self._default_api_url,
            'username': settings_map.get('sms_username') or self._default_username,
            'password': settings_map.get('sms_password') or self._default_password,
            'shortcode': settings_map.get('sms_shortcode') or self._default_shortcode,
            'sender_id': settings_map.get('sms_sender_id') or self._default_sender_id,
            'api_key': settings_map.get('sms_api_key') or self._default_api_key
        }

    async def send_sms(self, phone: str, message: str, db=None) -> bool:
        # Load settings from DB if db session provided, otherwise use defaults
        if db:
            config = self._get_db_settings(db)
        else:
            config = {
                'api_url': self._default_api_url,
                'username': self._default_username,
                'password': self._default_password,
                'shortcode': self._default_shortcode,
                'sender_id': self._default_sender_id,
                'api_key': self._default_api_key
            }

        if not config['api_url'] or not config['username']:
            logger.warning("SMS configuration not set, skipping SMS send")
            return False

        try:
            # Format phone number (remove leading zeros, add country code if needed)
            formatted_phone = self._format_phone(phone)

            # Truncate message to SMS limit
            truncated_message = message[:160]

            params = {
                "username": config['username'],
                "password": config['password'],
                "msg": truncated_message,
                "shortcode": config['shortcode'],
                "sender_id": config['sender_id'],
                "phone": formatted_phone,
                "api_key": config['api_key']
            }

            async with httpx.AsyncClient() as client:
                response = await client.get(config['api_url'], params=params, timeout=30.0)
                response.raise_for_status()
                logger.info(f"SMS API response: {response.text}")

            logger.info(f"SMS sent successfully to {formatted_phone}")
            return True
        except Exception as e:
            logger.error(f"Failed to send SMS to {phone}: {str(e)}")
            return False

    def _format_phone(self, phone: str) -> str:
        # Remove any spaces, dashes, or special characters
        phone = ''.join(filter(str.isdigit, phone))

        # If phone starts with 0, replace with country code
        if phone.startswith('0'):
            phone = '260' + phone[1:]
        elif not phone.startswith('260'):
            phone = '260' + phone

        return phone

    async def send_application_received(
        self,
        phone: str,
        name: str,
        course: str,
        ref_number: str,
        db=None
    ) -> bool:
        message = f"Dear {name}, your application for {course} at CodeSync Academy has been received. Ref: {ref_number}."
        return await self.send_sms(phone, message, db=db)

    async def send_application_approved(
        self,
        phone: str,
        name: str,
        course: str,
        db=None
    ) -> bool:
        message = f"Congratulations {name}! Your application for {course} has been approved. Check your email for login details."
        return await self.send_sms(phone, message, db=db)

    async def send_application_rejected(
        self,
        phone: str,
        name: str,
        course: str,
        db=None
    ) -> bool:
        message = f"Dear {name}, your application for {course} was not successful. Please check your email for details."
        return await self.send_sms(phone, message, db=db)

    async def send_login_credentials(
        self,
        phone: str,
        name: str,
        email: str,
        temp_password: str,
        db=None
    ) -> bool:
        message = f"Welcome {name}! Login: {email}, Password: {temp_password}. Change password after first login."
        return await self.send_sms(phone, message, db=db)

    async def send_2fa_code(
        self,
        phone: str,
        code: str,
        db=None
    ) -> bool:
        message = f"Your CodeSync Academy verification code is: {code}. Valid for 5 minutes."
        return await self.send_sms(phone, message, db=db)


sms_service = SMSService()
