from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional
import secrets

from ..database import get_db
from ..models import User, Role
from ..schemas.user import (
    UserCreate, UserResponse, UserLogin, Token, RefreshTokenRequest,
    PasswordChange, PasswordReset, TwoFactorSetup, TwoFactorVerify
)
from ..utils.security import (
    get_password_hash, verify_password,
    create_access_token, create_refresh_token, decode_token,
    generate_temp_password
)
from ..utils.totp import generate_totp_secret, verify_totp, generate_qr_code, generate_backup_codes
from ..middleware.auth import get_current_user, get_current_active_user
from ..services.email_service import email_service
from ..config import settings

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/login")
async def login(
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == credentials.email).first()

    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated"
        )

    # Check if 2FA is enabled
    if user.two_factor_enabled:
        # Create a temporary token for 2FA verification
        temp_token = create_access_token(
            {"sub": str(user.id), "email": user.email, "type": "2fa_pending"},
            expires_delta=timedelta(minutes=5)  # Short-lived token
        )
        return {
            "requires_2fa": True,
            "temp_token": temp_token,
            "message": "Please provide your 2FA code"
        }

    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()

    # Get user roles
    roles = [role.name for role in user.roles]

    # Create tokens
    token_data = {"sub": str(user.id), "email": user.email, "roles": roles}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user)
    )


@router.post("/login/2fa", response_model=Token)
async def login_2fa(
    temp_token: str,
    code: str,
    db: Session = Depends(get_db)
):
    """Complete login with 2FA verification"""
    payload = decode_token(temp_token)

    if payload is None or payload.get("type") != "2fa_pending":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired temporary token"
        )

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )

    if not user.two_factor_enabled or not user.two_factor_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA is not configured for this account"
        )

    # Verify TOTP code
    if not verify_totp(user.two_factor_secret, code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid 2FA code"
        )

    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()

    # Get user roles
    roles = [role.name for role in user.roles]

    # Create full tokens
    token_data = {"sub": str(user.id), "email": user.email, "roles": roles}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user)
    )


@router.post("/logout")
async def logout(current_user: User = Depends(get_current_active_user)):
    # In a real implementation, you would invalidate the token
    # by adding it to a blacklist in Redis
    return {"message": "Successfully logged out"}


@router.post("/refresh", response_model=Token)
async def refresh_token(
    token_request: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    payload = decode_token(token_request.refresh_token)

    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )

    roles = [role.name for role in user.roles]
    token_data = {"sub": str(user.id), "email": user.email, "roles": roles}
    new_access_token = create_access_token(token_data)
    new_refresh_token = create_refresh_token(token_data)

    return Token(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user)
    )


@router.post("/change-password")
async def change_password(
    password_data: PasswordChange,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    if not verify_password(password_data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )

    current_user.password_hash = get_password_hash(password_data.new_password)
    current_user.must_change_password = False
    db.commit()

    return {"message": "Password changed successfully"}


@router.post("/forgot-password")
async def forgot_password(
    email: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == email).first()

    if user:
        # Generate reset token
        reset_token = secrets.token_urlsafe(32)
        # In real implementation, store this token in Redis with expiration

        reset_link = f"{settings.STUDENT_PORTAL_URL}/reset-password?token={reset_token}"

        # Send email in background
        background_tasks.add_task(
            email_service.send_password_reset,
            user.email,
            user.full_name,
            reset_link,
            "1 hour",
            db
        )

    # Always return success to prevent email enumeration
    return {"message": "If the email exists, a password reset link has been sent"}


@router.post("/reset-password")
async def reset_password(
    data: PasswordReset,
    db: Session = Depends(get_db)
):
    # In real implementation, verify token from Redis
    # For now, this is a placeholder
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired reset token"
    )


@router.post("/setup-2fa", response_model=TwoFactorSetup)
async def setup_2fa(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    if current_user.two_factor_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA is already enabled"
        )

    secret = generate_totp_secret()
    qr_code = generate_qr_code(secret, current_user.email)
    backup_codes = generate_backup_codes()

    # Store secret temporarily (in real implementation, only save after verification)
    current_user.two_factor_secret = secret
    db.commit()

    return TwoFactorSetup(
        secret=secret,
        qr_code=qr_code,
        backup_codes=backup_codes
    )


@router.post("/verify-2fa")
async def verify_2fa(
    data: TwoFactorVerify,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    if not current_user.two_factor_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA setup not initiated"
        )

    if not verify_totp(current_user.two_factor_secret, data.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification code"
        )

    current_user.two_factor_enabled = True
    db.commit()

    return {"message": "2FA enabled successfully"}


@router.post("/disable-2fa")
async def disable_2fa(
    data: TwoFactorVerify,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    if not current_user.two_factor_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA is not enabled"
        )

    if not verify_totp(current_user.two_factor_secret, data.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification code"
        )

    current_user.two_factor_enabled = False
    current_user.two_factor_secret = None
    db.commit()

    return {"message": "2FA disabled successfully"}
