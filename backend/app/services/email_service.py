"""Email delivery utility for account verification OTP codes."""

from email.message import EmailMessage
import smtplib
from typing import Any, Dict

import requests

from app.config import settings


def send_otp_email(to_email: str, otp_code: str, full_name: str = "") -> Dict[str, Any]:
    """
    Send a 6-digit email verification OTP via Resend API or SMTP when configured.
    Falls back to preview mode when mail credentials are not configured.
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

    # 1. Try Resend HTTPS API if configured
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
                timeout=8,
            )
            if resp.status_code in (200, 201):
                return {
                    "sent": True,
                    "delivery_mode": "email",
                    "message": f"OTP sent to {to_email}. Check your inbox.",
                }
        except Exception as exc:
            print(f"Resend email delivery failed: {exc}")

    # 2. Try standard SMTP if configured (e.g. Gmail App Password / Outlook / Brevo)
    if settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
            msg["To"] = to_email
            msg.set_content(text_body)
            msg.add_alternative(html_body, subtype="html")

            if int(settings.SMTP_PORT) == 465:
                with smtplib.SMTP_SSL(settings.SMTP_HOST, 465, timeout=8) as server:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(settings.SMTP_HOST, int(settings.SMTP_PORT), timeout=8) as server:
                    server.starttls()
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                    server.send_message(msg)
            return {
                "sent": True,
                "delivery_mode": "email",
                "message": f"OTP sent to {to_email}. Check your inbox.",
            }
        except Exception as exc:
            print(f"SMTP email delivery failed: {exc}")

    # 3. Preview fallback when email provider credentials are not configured
    print(f"[OTP PREVIEW] Email={to_email} OTP={otp_code}")
    return {
        "sent": False,
        "delivery_mode": "preview",
        "message": (
            f"Verification OTP generated for {to_email}. "
            "No SMTP/Resend mail key is configured on the server, so use the verification code shown below."
        ),
    }
