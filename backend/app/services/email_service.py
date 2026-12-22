"""Email delivery utility for account verification OTP codes (Gmail SMTP & Resend API)."""

from email.message import EmailMessage
import smtplib
from typing import Any, Dict

import requests

from app.config import settings


def send_otp_email(to_email: str, otp_code: str, full_name: str = "") -> Dict[str, Any]:
    """
    Send a 6-digit email verification OTP to the user's email inbox via Resend API or SMTP (Gmail/etc.).
    Returns {"sent": True, "delivery_mode": "email", "message": ...} on success, or
    {"sent": False, "delivery_mode": "unconfigured"|"error", "error": ...} on failure.
    """
    greeting = f"Hi {full_name}," if full_name else "Hi,"
    subject = f"PriceVision AI Verification Code: {otp_code}"
    text_body = (
        f"{greeting}\n\n"
        f"Your PriceVision AI email verification OTP code is: {otp_code}\n"
        f"This code expires in 10 minutes.\n\n"
        f"If you did not request this account, please ignore this email.\n"
    )
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: auto; padding: 24px; background: #041014; color: #ecfeff; border-radius: 16px; border: 1px solid #0d9488;">
      <h2 style="color: #34d399; margin-top: 0;">PriceVision AI Verification</h2>
      <p>{greeting}</p>
      <p>Use the one-time password (OTP) below to verify your email and complete creating your account:</p>
      <div style="font-size: 30px; font-weight: 800; letter-spacing: 6px; text-align: center; padding: 16px; margin: 20px 0; background: #020709; border: 1px solid #22d3ee; border-radius: 12px; color: #22d3ee;">
        {otp_code}
      </div>
      <p style="font-size: 12px; color: #94a3b8;">This OTP expires in 10 minutes. Once verified, sign in with your Email ID and Password.</p>
    </div>
    """

    # 1. Resend HTTPS API (if RESEND_API_KEY configured)
    if settings.RESEND_API_KEY:
        try:
            sender = settings.SMTP_FROM or "PriceVision AI <onboarding@resend.dev>"
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": sender,
                    "to": [to_email],
                    "subject": subject,
                    "text": text_body,
                    "html": html_body,
                },
                timeout=10,
            )
            if resp.status_code in (200, 201):
                return {
                    "sent": True,
                    "delivery_mode": "email",
                    "message": f"Verification OTP sent to {to_email}. Check your inbox and spam folder.",
                }
            return {
                "sent": False,
                "delivery_mode": "error",
                "error": f"Resend API rejected email ({resp.status_code}): {resp.text[:160]}",
            }
        except Exception as exc:
            return {
                "sent": False,
                "delivery_mode": "error",
                "error": f"Resend email delivery failed: {exc}",
            }

    # 2. SMTP delivery (auto-defaults to Gmail SMTP when SMTP_USER is provided without SMTP_HOST)
    smtp_user = (settings.SMTP_USER or "").strip()
    smtp_password = (settings.SMTP_PASSWORD or "").strip()
    smtp_host = (settings.SMTP_HOST or "").strip()
    if not smtp_host and smtp_user:
        smtp_host = "smtp.gmail.com"
    smtp_port = int(settings.SMTP_PORT or 587)

    if smtp_host and smtp_user and smtp_password:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM or smtp_user
            msg["To"] = to_email
            msg.set_content(text_body)
            msg.add_alternative(html_body, subtype="html")

            if smtp_port == 465:
                with smtplib.SMTP_SSL(smtp_host, 465, timeout=10) as server:
                    server.login(smtp_user, smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                    server.starttls()
                    server.login(smtp_user, smtp_password)
                    server.send_message(msg)
            return {
                "sent": True,
                "delivery_mode": "email",
                "message": f"Verification OTP sent to {to_email}. Check your Gmail inbox (and Spam folder).",
            }
        except Exception as exc:
            return {
                "sent": False,
                "delivery_mode": "error",
                "error": f"SMTP login/send failed ({smtp_host}): {exc}",
            }

    return {
        "sent": False,
        "delivery_mode": "unconfigured",
        "error": (
            "Real email delivery is not configured yet on the server. "
            "Set SMTP_USER (your Gmail address) + SMTP_PASSWORD (Gmail 16-character App Password), "
            "or RESEND_API_KEY in Vercel Environment Variables."
        ),
    }
