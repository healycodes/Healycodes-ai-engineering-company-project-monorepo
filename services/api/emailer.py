"""Transactional email through Resend (https://resend.com).

Set RESEND_API_KEY in .env to send real emails. Without it (local development,
tests) the message is written to the server log instead, so the reset flow can
still be tried end to end.

With Resend's onboarding sender (onboarding@resend.dev) and no verified domain,
Resend only delivers to the email address of your own Resend account.
"""

from __future__ import annotations

import html
import logging

import httpx

from config import get_settings

log = logging.getLogger("nexova.email")
RESEND_URL = "https://api.resend.com/emails"


class EmailError(Exception):
    """The email provider refused or could not be reached."""


def reset_email(link: str, name: str | None, minutes: int) -> tuple[str, str, str]:
    """Return (subject, html, text) for a password reset email. Readable on a phone."""
    hello = f"Hi {name}," if name else "Hi,"
    safe_link = html.escape(link, quote=True)
    subject = "Reset your Nexova password"
    text = (
        f"{hello}\n\n"
        "We received a request to reset the password of your Nexova account.\n"
        f"Open this link to choose a new password (it works once and expires in {minutes} minutes):\n\n"
        f"{link}\n\n"
        "If you didn't ask for this, you can ignore this email. Your password stays the same.\n\n"
        "Nexova Solutions"
    )
    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{subject}</title>
</head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#0f172a;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:24px 12px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:16px;border:1px solid #e2e8f0;">
        <tr><td style="padding:28px 24px 8px;font-size:18px;font-weight:700;">Nexova<span style="color:#4f46e5;">.</span></td></tr>
        <tr><td style="padding:8px 24px 0;font-size:22px;font-weight:700;line-height:1.3;">Reset your password</td></tr>
        <tr><td style="padding:12px 24px 0;font-size:16px;line-height:1.6;color:#334155;">
          {html.escape(hello)}<br>We received a request to reset the password of your Nexova account.
        </td></tr>
        <tr><td style="padding:24px;">
          <a href="{safe_link}" style="display:block;text-align:center;background:#4f46e5;color:#ffffff;text-decoration:none;font-size:16px;font-weight:700;padding:14px 20px;border-radius:12px;">Choose a new password</a>
        </td></tr>
        <tr><td style="padding:0 24px;font-size:14px;line-height:1.6;color:#64748b;">
          The link works once and expires in {minutes} minutes. If the button doesn't work, copy this address into your browser:<br>
          <a href="{safe_link}" style="color:#4f46e5;word-break:break-all;">{safe_link}</a>
        </td></tr>
        <tr><td style="padding:20px 24px 28px;font-size:14px;line-height:1.6;color:#64748b;">
          If you didn't ask for this, ignore this email. Your password stays the same.
        </td></tr>
      </table>
      <p style="font-size:12px;color:#94a3b8;margin:16px 0 0;">Nexova Solutions · Valencia · Miami</p>
    </td></tr>
  </table>
</body>
</html>"""
    return subject, body, text


def send_email(to: str, subject: str, html_body: str, text: str) -> None:
    settings = get_settings()
    if not settings.resend_api_key:
        # Development without a key: print the message so the link can be opened by hand.
        log.warning("RESEND_API_KEY is not set, so this email was NOT sent.\nTo: %s\nSubject: %s\n\n%s", to, subject, text)
        print(f"\n--- EMAIL (not sent: RESEND_API_KEY missing) ---\nTo: {to}\nSubject: {subject}\n\n{text}\n---\n", flush=True)
        return
    try:
        res = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={"from": settings.email_from, "to": [to], "subject": subject, "html": html_body, "text": text},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise EmailError(f"Could not reach Resend: {exc.__class__.__name__}") from exc
    if res.status_code >= 400:
        # Never log the API key; Resend's error body explains the problem (e.g. unverified recipient).
        raise EmailError(f"Resend refused the email ({res.status_code}): {res.text[:300]}")


def send_password_reset(to: str, link: str, name: str | None) -> None:
    """Background task: errors are logged, never shown to the person who asked (no enumeration)."""
    minutes = get_settings().reset_token_expire_minutes
    subject, html_body, text = reset_email(link, name, minutes)
    try:
        send_email(to, subject, html_body, text)
    except EmailError:
        log.exception("Password reset email to %s failed", to)
