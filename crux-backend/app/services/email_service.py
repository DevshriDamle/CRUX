"""
CRUX — Transactional email.

SMTP is blocking, so every send is pushed onto a worker thread. When SMTP is not
configured (the default in development) the message is logged instead, which
keeps signup and password-reset flows fully usable locally.
"""
from __future__ import annotations

import asyncio
import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Optional
from urllib.parse import quote

from app.core.config import settings

logger = logging.getLogger(__name__)

_BASE_TEMPLATE = """\
<!doctype html>
<html>
  <body style="margin:0;padding:0;background:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F8FAFC;padding:32px 12px;">
      <tr><td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border:1px solid rgba(13,43,82,0.1);border-radius:14px;overflow:hidden;">
          <tr><td style="background:#0B6E88;padding:20px 28px;">
            <span style="color:#ffffff;font-size:20px;font-weight:700;letter-spacing:-0.02em;">CRUX</span>
            <span style="color:rgba(255,255,255,0.7);font-size:12px;margin-left:10px;">Turning Problems into Teams</span>
          </td></tr>
          <tr><td style="padding:28px;color:#0D2B52;font-size:15px;line-height:1.6;">
            {body}
          </td></tr>
          <tr><td style="padding:18px 28px;border-top:1px solid rgba(13,43,82,0.08);color:#5A6C80;font-size:12px;">
            You are receiving this because you have a CRUX account.
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>
"""

_BUTTON = (
    '<a href="{url}" style="display:inline-block;background:#0B6E88;color:#ffffff;'
    'text-decoration:none;padding:11px 22px;border-radius:8px;font-weight:600;'
    'font-size:14px;margin:18px 0;">{label}</a>'
)


def _render(body_html: str) -> str:
    return _BASE_TEMPLATE.format(body=body_html)


def _greeting(name: str) -> str:
    return f"<p>Hi {html.escape(name or 'there')},</p>"


# -- TEMPLATES --------------------------------------------------
def build_email(template: str, context: dict) -> tuple[str, str, str]:
    """Return `(subject, html_body, text_body)` for a named template."""
    name = context.get("name", "there")
    frontend = settings.FRONTEND_URL.rstrip("/")

    if template == "email_verify":
        url = f"{frontend}/auth/verify-email?token={quote(context['token'])}"
        subject = "Verify your CRUX account"
        body = (
            _greeting(name)
            + "<p>Welcome to CRUX. Confirm your email address to unlock team "
            "creation, discussions and AI matching.</p>"
            + _BUTTON.format(url=url, label="Verify my email")
            + "<p style='color:#5A6C80;font-size:13px;'>This link expires in 24 hours. "
            "If you did not create a CRUX account you can ignore this email.</p>"
        )
        text = f"Hi {name},\n\nVerify your CRUX email: {url}\n\nThis link expires in 24 hours."
        return subject, _render(body), text

    if template == "password_reset":
        url = f"{frontend}/auth/reset-password?token={quote(context['token'])}"
        subject = "Reset your CRUX password"
        body = (
            _greeting(name)
            + "<p>We received a request to reset your CRUX password.</p>"
            + _BUTTON.format(url=url, label="Choose a new password")
            + "<p style='color:#5A6C80;font-size:13px;'>This link expires in 2 hours. "
            "If you did not request a reset, nothing has changed - you can ignore this email.</p>"
        )
        text = f"Hi {name},\n\nReset your CRUX password: {url}\n\nThis link expires in 2 hours."
        return subject, _render(body), text

    if template == "password_changed":
        subject = "Your CRUX password was changed"
        body = (
            _greeting(name)
            + "<p>Your CRUX password was just changed. If this was you, no action is needed.</p>"
            + "<p>If it was not, reset your password immediately and contact support.</p>"
        )
        return subject, _render(body), f"Hi {name},\n\nYour CRUX password was just changed."

    # Generic notification fan-out (team invites, join requests, mentions...).
    title = context.get("title", "You have an update on CRUX")
    detail = context.get("body") or ""
    action_url = context.get("action_url")
    body = _greeting(name) + f"<p><strong>{html.escape(title)}</strong></p>"
    if detail:
        body += f"<p>{html.escape(detail)}</p>"
    if action_url:
        full = action_url if action_url.startswith("http") else f"{frontend}{action_url}"
        body += _BUTTON.format(url=full, label="Open in CRUX")
    text = f"Hi {name},\n\n{title}\n\n{detail}"
    return title, _render(body), text


# -- SENDING ----------------------------------------------------
def _send_smtp_blocking(to: str, subject: str, html_body: str, text_body: str) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.FROM_NAME} <{settings.FROM_EMAIL}>"
    message["To"] = to
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, context=context, timeout=20) as server:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(message)
        return

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
        server.ehlo()
        if settings.SMTP_STARTTLS:
            server.starttls(context=context)
            server.ehlo()
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(message)


async def send_email(
    to: str,
    template: str,
    context: Optional[dict] = None,
    subject: Optional[str] = None,
) -> bool:
    """Send one transactional email. Never raises - delivery is best-effort."""
    context = context or {}
    try:
        rendered_subject, html_body, text_body = build_email(template, context)
    except Exception:
        logger.exception("Failed to render email template %r", template)
        return False

    final_subject = subject or rendered_subject

    if not settings.email_configured:
        logger.info(
            "[email:not-configured] to=%s subject=%r\n%s",
            to, final_subject, text_body,
        )
        return False

    try:
        await asyncio.to_thread(_send_smtp_blocking, to, final_subject, html_body, text_body)
        logger.info("Email sent to %s (%s)", to, template)
        return True
    except Exception as exc:
        logger.error("Failed to send %s email to %s: %s", template, to, exc)
        return False
