"""CRUX API — Authentication endpoints (Feature 1)."""
from fastapi import APIRouter, Request

from app.core.config import settings
from app.core.dependencies import CurrentUser, DBSession
from app.core.security import create_oauth_state, verify_oauth_state
from app.schemas.common import Message
from app.schemas.user import (
    ChangePasswordRequest, ForgotPasswordRequest, GoogleAuthUrlResponse,
    GoogleCallbackRequest, LoginRequest, RefreshRequest, RegisterRequest,
    ResetPasswordRequest, TokenResponse, VerifyEmailRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(body: RegisterRequest, db: DBSession, request: Request):
    """Create an account and return a token pair."""
    return await AuthService(db, request).register(body)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: DBSession, request: Request):
    return await AuthService(db, request).login(body.email, body.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: DBSession, request: Request):
    return await AuthService(db, request).refresh_token(body.refresh_token)


@router.post("/logout", response_model=Message)
async def logout(current_user: CurrentUser):
    """
    Tokens are stateless, so logging out is a client-side operation: drop the
    access and refresh tokens. This endpoint exists so the client has a single
    place to confirm the session was valid.
    """
    return Message(message="Signed out")


# -- GOOGLE OAUTH -----------------------------------------------
@router.get("/google", response_model=GoogleAuthUrlResponse)
async def google_login(db: DBSession):
    """Return the Google consent URL plus a signed CSRF state parameter."""
    state = create_oauth_state()
    return GoogleAuthUrlResponse(
        auth_url=AuthService(db).google_auth_url(state), state=state
    )


@router.post("/google/callback", response_model=TokenResponse)
async def google_callback(body: GoogleCallbackRequest, db: DBSession, request: Request):
    """
    Exchange the authorization code for CRUX tokens.

    The frontend callback page posts here so the code never lands in a
    server-rendered redirect (and so tokens are never put in a URL).
    """
    from app.core.exceptions import BadRequestError

    if body.state and not verify_oauth_state(body.state):
        raise BadRequestError("Sign-in session expired. Please try again.")
    return await AuthService(db, request).google_callback(body.code)


@router.get("/google/callback", response_model=TokenResponse, include_in_schema=False)
async def google_callback_get(code: str, db: DBSession, request: Request, state: str = ""):
    """Kept for redirect URIs configured to point straight at the API."""
    from app.core.exceptions import BadRequestError

    if state and not verify_oauth_state(state):
        raise BadRequestError("Sign-in session expired. Please try again.")
    return await AuthService(db, request).google_callback(code)


# -- EMAIL VERIFICATION -----------------------------------------
@router.post("/verify-email", response_model=Message)
async def verify_email(body: VerifyEmailRequest, db: DBSession, request: Request):
    await AuthService(db, request).verify_email(body.token)
    return Message(message="Email verified successfully")


@router.get("/verify-email", response_model=Message, include_in_schema=False)
async def verify_email_get(token: str, db: DBSession, request: Request):
    await AuthService(db, request).verify_email(token)
    return Message(message="Email verified successfully")


@router.post("/resend-verification", response_model=Message, status_code=202)
async def resend_verification(current_user: CurrentUser, db: DBSession, request: Request):
    await AuthService(db, request).resend_verification(current_user)
    return Message(message="Verification email sent")


# -- PASSWORD ---------------------------------------------------
@router.post("/forgot-password", response_model=Message, status_code=202)
async def forgot_password(body: ForgotPasswordRequest, db: DBSession, request: Request):
    """Always returns 202 - the response never reveals whether the email exists."""
    await AuthService(db, request).forgot_password(body.email)
    return Message(message="If that email exists, a reset link has been sent")


@router.post("/reset-password", response_model=Message)
async def reset_password(body: ResetPasswordRequest, db: DBSession, request: Request):
    await AuthService(db, request).reset_password(body.token, body.new_password)
    return Message(message="Password reset successfully")


@router.post("/change-password", response_model=Message)
async def change_password(
    body: ChangePasswordRequest, current_user: CurrentUser, db: DBSession, request: Request
):
    await AuthService(db, request).change_password(
        current_user, body.current_password, body.new_password
    )
    return Message(message="Password changed successfully")


@router.get("/config", tags=["Auth"])
async def auth_config():
    """What the frontend needs to know before rendering the auth screens."""
    return {
        "google_enabled": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
        "email_enabled": settings.email_configured,
        "min_password_length": 8,
    }
