from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from ..database import get_db
from ..models import SystemSetting, User
from ..schemas.system import SettingUpdate, SettingResponse
from ..middleware.auth import get_current_active_user, require_roles

router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


@router.get("/", response_model=List[SettingResponse])
async def list_settings(
    category: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    query = db.query(SystemSetting)

    if category:
        query = query.filter(SystemSetting.category == category)

    settings = query.order_by(SystemSetting.category, SystemSetting.setting_key).all()

    # Mask sensitive values
    user_roles = [role.name for role in current_user.roles]
    if "superuser" not in user_roles:
        for setting in settings:
            if setting.is_sensitive:
                setting.setting_value = "********"

    return [SettingResponse.model_validate(s) for s in settings]


@router.get("/{key}", response_model=SettingResponse)
async def get_setting(
    key: str,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    setting = db.query(SystemSetting).filter(SystemSetting.setting_key == key).first()

    if not setting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Setting not found"
        )

    # Mask sensitive values for non-superusers
    user_roles = [role.name for role in current_user.roles]
    if setting.is_sensitive and "superuser" not in user_roles:
        setting.setting_value = "********"

    return SettingResponse.model_validate(setting)


@router.put("/{key}", response_model=SettingResponse)
async def update_setting(
    key: str,
    setting_data: SettingUpdate,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    setting = db.query(SystemSetting).filter(SystemSetting.setting_key == key).first()

    if not setting:
        # Create new setting
        setting = SystemSetting(
            setting_key=key,
            setting_value=setting_data.setting_value,
            setting_type=setting_data.setting_type or "string",
            description=setting_data.description,
            updated_by=current_user.id
        )
        db.add(setting)
    else:
        # Only superuser can update sensitive settings
        user_roles = [role.name for role in current_user.roles]
        if setting.is_sensitive and "superuser" not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only superuser can modify sensitive settings"
            )

        setting.setting_value = setting_data.setting_value
        if setting_data.setting_type:
            setting.setting_type = setting_data.setting_type
        if setting_data.description:
            setting.description = setting_data.description
        setting.updated_by = current_user.id

    db.commit()
    db.refresh(setting)

    return SettingResponse.model_validate(setting)


@router.get("/payment-config/all")
async def get_payment_config(
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    keys = [
        "cgrate_api_url", "cgrate_api_key", "cgrate_secret",
        "cgrate_callback_url", "payment_enabled"
    ]

    config = {}
    for key in keys:
        setting = db.query(SystemSetting).filter(
            SystemSetting.setting_key == key
        ).first()
        if setting:
            user_roles = [role.name for role in current_user.roles]
            if setting.is_sensitive and "superuser" not in user_roles:
                config[key] = "********"
            else:
                config[key] = setting.setting_value
        else:
            config[key] = None

    return config


@router.put("/payment-config/all")
async def update_payment_config(
    config: dict,
    current_user: User = Depends(require_roles(["superuser"])),
    db: Session = Depends(get_db)
):
    valid_keys = [
        "cgrate_api_url", "cgrate_api_key", "cgrate_secret",
        "cgrate_callback_url", "payment_enabled"
    ]

    for key, value in config.items():
        if key not in valid_keys:
            continue

        setting = db.query(SystemSetting).filter(
            SystemSetting.setting_key == key
        ).first()

        if setting:
            setting.setting_value = str(value)
            setting.updated_by = current_user.id
        else:
            setting = SystemSetting(
                setting_key=key,
                setting_value=str(value),
                category="payment",
                is_sensitive=key in ["cgrate_api_key", "cgrate_secret"],
                updated_by=current_user.id
            )
            db.add(setting)

    db.commit()

    return {"message": "Payment configuration updated"}


@router.get("/notification-config/all")
async def get_notification_config(
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    keys = [
        "smtp_host", "smtp_port", "smtp_username", "smtp_password",
        "email_from_name", "email_from",
        "sms_api_url", "sms_username", "sms_password",
        "sms_shortcode", "sms_sender_id", "sms_api_key"
    ]

    config = {}
    for key in keys:
        setting = db.query(SystemSetting).filter(
            SystemSetting.setting_key == key
        ).first()
        if setting:
            user_roles = [role.name for role in current_user.roles]
            if setting.is_sensitive and "superuser" not in user_roles:
                config[key] = "********"
            else:
                config[key] = setting.setting_value
        else:
            config[key] = None

    return config


@router.put("/notification-config/all")
async def update_notification_config(
    config: dict,
    current_user: User = Depends(require_roles(["superuser"])),
    db: Session = Depends(get_db)
):
    sensitive_keys = ["smtp_password", "sms_password", "sms_api_key"]

    for key, value in config.items():
        setting = db.query(SystemSetting).filter(
            SystemSetting.setting_key == key
        ).first()

        category = "email" if key.startswith("smtp") or key.startswith("email") else "sms"

        if setting:
            setting.setting_value = str(value)
            setting.updated_by = current_user.id
        else:
            setting = SystemSetting(
                setting_key=key,
                setting_value=str(value),
                category=category,
                is_sensitive=key in sensitive_keys,
                updated_by=current_user.id
            )
            db.add(setting)

    db.commit()

    return {"message": "Notification configuration updated"}
