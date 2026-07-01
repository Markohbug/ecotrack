import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib

from src.config import settings

logger = logging.getLogger(__name__)


async def send_email(to: str, subject: str, html_body: str) -> bool:
    if not settings.SMTP_HOST or "smtp.example.com" in settings.SMTP_HOST:
        logger.warning("SMTP not configured — skipping email to %s", to)
        return False

    msg = MIMEMultipart("alternative")
    msg["From"] = settings.SMTP_FROM or "noreply@ecotrack.com"
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASS,
            use_tls=False,
            start_tls=True,
        )
        logger.info("Email sent to %s", to)
        return True
    except Exception as e:
        logger.error("Failed to send email to %s: %s", to, e)
        return False


async def send_password_reset_email(to: str, name: str, reset_link: str) -> bool:
    subject = "Reset Your EcoTrack Password"
    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; background: #f0fdf4; padding: 40px;">
  <table style="max-width: 600px; margin: 0 auto; background: white; border-radius: 16px; overflow: hidden;">
    <tr><td style="background: #22c55e; padding: 32px; text-align: center;">
      <h1 style="color: white; margin: 0; font-size: 24px;">EcoTrack</h1>
    </td></tr>
    <tr><td style="padding: 32px;">
      <h2 style="color: #166534;">Hi {name},</h2>
      <p style="color: #4b5563; line-height: 1.6;">We received a request to reset your password. Click the button below to create a new one.</p>
      <p style="text-align: center; margin: 32px 0;">
        <a href="{reset_link}" style="background: #22c55e; color: white; padding: 14px 32px; border-radius: 12px; text-decoration: none; font-weight: bold; display: inline-block;">Reset Password</a>
      </p>
      <p style="color: #9ca3af; font-size: 14px;">This link expires in 1 hour. If you didn't request this, you can safely ignore this email.</p>
    </td></tr>
  </table>
</body>
</html>"""
    return await send_email(to, subject, html)


async def send_welcome_email(to: str, name: str) -> bool:
    subject = "Welcome to EcoTrack!"
    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; background: #f0fdf4; padding: 40px;">
  <table style="max-width: 600px; margin: 0 auto; background: white; border-radius: 16px; overflow: hidden;">
    <tr><td style="background: #22c55e; padding: 32px; text-align: center;">
      <h1 style="color: white; margin: 0; font-size: 24px;">Welcome to EcoTrack!</h1>
    </td></tr>
    <tr><td style="padding: 32px;">
      <h2 style="color: #166534;">Hi {name},</h2>
      <p style="color: #4b5563; line-height: 1.6;">Thanks for joining EcoTrack! We're excited to help you make a positive impact on the environment through proper waste management and recycling.</p>
      <p style="color: #4b5563; line-height: 1.6;">Here's what you can do:</p>
      <ul style="color: #4b5563; line-height: 1.8;">
        <li>Schedule a waste pickup from your dashboard</li>
        <li>Track your collectors in real-time</li>
        <li>Earn rewards for every pickup</li>
        <li>Monitor your environmental impact</li>
      </ul>
      <p style="color: #4b5563; line-height: 1.6;">If you have any questions, feel free to reach out to our support team.</p>
      <p style="color: #4b5563; line-height: 1.6;">Happy recycling!<br>The EcoTrack Team</p>
    </td></tr>
  </table>
</body>
</html>"""
    return await send_email(to, subject, html)
