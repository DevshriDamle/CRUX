"""
CRUX Auth Service — registration, login, Google OAuth, tokens, password reset.
"""
from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

import httpx
from fastapi import Request
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnauthorizedError
from app.core.security import (
    create_access_token, create_refresh_token, generate_opaque_token,
    get_user_id_from_token, hash_opaque_token, hash_password, verify_password,
)
from app.models.user import AuthToken, User
from app.schemas.user import RegisterRequest, TokenResponse
from app.services import audit_service
from app.services.email_service import send_email
from app.services.user_service import UserService
from app.utils.slugify import make_username

logger = logging.getLogger(__name__)

EMAIL_VERIFY_TTL_HOURS = 24
PASSWORD_RESET_TTL_HOURS = 2

# A dummy hash so a login attempt against an unknown email costs the same time
# as one against a real account (no user enumeration via response timing).
_DUMMY_HASH = hash_password("crux-timing-equaliser")


class AuthService:
    def __init__(self, db: AsyncSession, request: Optional[Request] = None):
        self.db = db
        self.request = request
        self.user_svc = UserService(db)

    # -- REGISTER -----------------------------------------------
    async def register(self, data: RegisterRequest) -> TokenResponse:
        if await self.user_svc.get_by_email(data.email):
            raise ConflictError("Email already registered")
        if await self.user_svc.get_by_username(data.username):
            raise ConflictError("Username already taken")

        user = User(
            email=data.email.lower(),
            username=data.username.lower(),
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
            email_verified=False,
        )
        self.db.add(user)
        await self.db.flush()

        await self._send_verification_email(user)
        await audit_service.record_audit(
            self.db, audit_service.AUTH_REGISTER,
            actor_id=user.id, target_type="user", target_id=user.id,
            request=self.request,
        )

        # Seed the profile vector so AI matching works from the very first login.
        try:
            from app.services.matching_service import upsert_user_embedding

            await upsert_user_embedding(user, self.db)
        except Exception:
            logger.debug("Initial embedding skipped for %s", user.id, exc_info=True)

        return self._build_token_response(user)

    # -- LOGIN --------------------------------------------------
    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self.user_svc.get_by_email(email)

        # Always run a hash comparison so timing does not reveal account existence.
        password_ok = verify_password(password, user.hashed_password if user else _DUMMY_HASH)

        if not user or not user.hashed_password or not password_ok:
            await audit_service.record_audit(
                self.db, audit_service.AUTH_LOGIN_FAILED,
                actor_id=user.id if user else None,
                target_type="user", target_id=user.id if user else email,
                detail={"email": email},
                request=self.request,
            )
            raise UnauthorizedError("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedError("This account has been deactivated")
        if user.is_suspended:
            raise UnauthorizedError(
                f"Account suspended: {user.suspended_reason or 'contact support'}"
            )

        user.last_seen_at = datetime.now(timezone.utc)
        await audit_service.record_audit(
            self.db, audit_service.AUTH_LOGIN,
            actor_id=user.id, target_type="user", target_id=user.id,
            request=self.request,
        )
        return self._build_token_response(user)

    # -- REFRESH ------------------------------------------------
    async def refresh_token(self, refresh_token: str) -> TokenResponse:
        from jose import JWTError

        try:
            user_id = get_user_id_from_token(refresh_token, token_type="refresh")
        except JWTError:
            raise UnauthorizedError("Invalid or expired refresh token")

        user = await self.user_svc.get_by_id(user_id)
        if not user or not user.is_active or user.is_suspended:
            raise UnauthorizedError("Account is no longer active")

        return self._build_token_response(user)

    # -- GOOGLE OAUTH -------------------------------------------
    def google_auth_url(self, state: str) -> str:
        from urllib.parse import urlencode

        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "include_granted_scopes": "true",
            "prompt": "select_account",
            "state": state,
        }
        return f"{settings.GOOGLE_AUTH_URL}?{urlencode(params)}"

    async def google_callback(self, code: str) -> TokenResponse:
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise BadRequestError("Google sign-in is not configured on this server")

        async with httpx.AsyncClient(timeout=15) as client:
            token_resp = await client.post(
                settings.GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                logger.warning("Google token exchange failed: %s", token_resp.text[:400])
                raise BadRequestError("Google sign-in failed. Please try again.")
            tokens = token_resp.json()

            info_resp = await client.get(
                settings.GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            if info_resp.status_code != 200:
                raise BadRequestError("Could not read your Google profile")
            info = info_resp.json()

        google_id = info.get("sub")
        email = (info.get("email") or "").lower()
        name = info.get("name") or email.split("@")[0]
        avatar = info.get("picture")

        if not google_id or not email:
            raise BadRequestError("Google did not return an email address")
        if not info.get("email_verified", True):
            raise BadRequestError("Please verify your email with Google first")

        user = (
            await self.db.execute(select(User).where(User.google_id == google_id))
        ).scalar_one_or_none()

        if user is None:
            user = await self.user_svc.get_by_email(email)
            if user is not None:
                # Link Google to the existing password account.
                user.google_id = google_id
                user.avatar_url = user.avatar_url or avatar
                user.email_verified = True
                await audit_service.record_audit(
                    self.db, audit_service.AUTH_GOOGLE_LINK,
                    actor_id=user.id, target_type="user", target_id=user.id,
                    request=self.request,
                )
            else:
                user = User(
                    email=email,
                    username=await make_username(name, self.db),
                    full_name=name,
                    avatar_url=avatar,
                    google_id=google_id,
                    email_verified=True,
                )
                self.db.add(user)
                await self.db.flush()
                await audit_service.record_audit(
                    self.db, audit_service.AUTH_REGISTER,
                    actor_id=user.id, target_type="user", target_id=user.id,
                    detail={"provider": "google"}, request=self.request,
                )

        if user.is_suspended:
            raise UnauthorizedError(
                f"Account suspended: {user.suspended_reason or 'contact support'}"
            )

        user.last_seen_at = datetime.now(timezone.utc)
        return self._build_token_response(user)

    # -- EMAIL VERIFICATION -------------------------------------
    async def verify_email(self, token: str) -> None:
        record = await self._consume_token(token, "email_verify")
        user = await self.user_svc.get_by_id(record.user_id)
        if user is None:
            raise NotFoundError("User")
        user.email_verified = True

    async def resend_verification(self, user: User) -> None:
        if user.email_verified:
            raise BadRequestError("Your email is already verified")
        # Invalidate any outstanding verification links first.
        await self.db.execute(
            delete(AuthToken).where(
                AuthToken.user_id == user.id,
                AuthToken.token_type == "email_verify",
                AuthToken.used_at.is_(None),
            )
            .execution_options(synchronize_session=False)
        )
        await self._send_verification_email(user)

    # -- PASSWORD -----------------------------------------------
    async def forgot_password(self, email: str) -> None:
        """Always succeeds from the caller's perspective - no account enumeration."""
        user = await self.user_svc.get_by_email(email)
        if user is None or not user.is_active:
            return

        await self.db.execute(
            delete(AuthToken).where(
                AuthToken.user_id == user.id,
                AuthToken.token_type == "password_reset",
                AuthToken.used_at.is_(None),
            )
            .execution_options(synchronize_session=False)
        )
        raw = await self._create_auth_token(user.id, "password_reset", PASSWORD_RESET_TTL_HOURS)
        await send_email(
            to=user.email,
            template="password_reset",
            context={"name": user.full_name, "token": raw},
        )

    async def reset_password(self, token: str, new_password: str) -> None:
        record = await self._consume_token(token, "password_reset")
        user = await self.user_svc.get_by_id(record.user_id)
        if user is None:
            raise NotFoundError("User")

        user.hashed_password = hash_password(new_password)
        # A reset also confirms control of the mailbox.
        user.email_verified = True

        await audit_service.record_audit(
            self.db, audit_service.AUTH_PASSWORD_RESET,
            actor_id=user.id, target_type="user", target_id=user.id,
            request=self.request,
        )
        await send_email(
            to=user.email, template="password_changed", context={"name": user.full_name}
        )

    async def change_password(self, user: User, current: str, new_password: str) -> None:
        if user.hashed_password and not verify_password(current, user.hashed_password):
            raise BadRequestError("Your current password is incorrect")
        if verify_password(new_password, user.hashed_password):
            raise BadRequestError("Please choose a password you have not used before")

        user.hashed_password = hash_password(new_password)
        await audit_service.record_audit(
            self.db, audit_service.AUTH_PASSWORD_CHANGED,
            actor_id=user.id, target_type="user", target_id=user.id,
            request=self.request,
        )
        await send_email(
            to=user.email, template="password_changed", context={"name": user.full_name}
        )

    # -- HELPERS ------------------------------------------------
    def _build_token_response(self, user: User) -> TokenResponse:
        return TokenResponse(
            access_token=create_access_token(user.id, role=user.role.value),
            refresh_token=create_refresh_token(user.id),
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def _send_verification_email(self, user: User) -> None:
        raw = await self._create_auth_token(user.id, "email_verify", EMAIL_VERIFY_TTL_HOURS)
        await send_email(
            to=user.email,
            template="email_verify",
            context={"name": user.full_name, "token": raw},
        )

    async def _create_auth_token(self, user_id: UUID, token_type: str, ttl_hours: int) -> str:
        raw, hashed = generate_opaque_token()
        self.db.add(
            AuthToken(
                user_id=user_id,
                token_hash=hashed,
                token_type=token_type,
                expires_at=datetime.now(timezone.utc) + timedelta(hours=ttl_hours),
            )
        )
        await self.db.flush()
        return raw

    async def _consume_token(self, raw_token: str, token_type: str) -> AuthToken:
        """Look up a single-use token and mark it spent in the same transaction."""
        record = (
            await self.db.execute(
                select(AuthToken).where(
                    AuthToken.token_hash == hash_opaque_token(raw_token),
                    AuthToken.token_type == token_type,
                    AuthToken.used_at.is_(None),
                    AuthToken.expires_at > datetime.now(timezone.utc),
                )
            )
        ).scalar_one_or_none()

        if record is None:
            raise BadRequestError("This link is invalid or has expired")

        record.used_at = datetime.now(timezone.utc)
        await self.db.flush()
        return record

    @staticmethod
    def new_oauth_nonce() -> str:
        return secrets.token_urlsafe(16)
