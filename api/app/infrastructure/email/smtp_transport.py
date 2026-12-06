# api/app/infrastructure/email/smtp_transport.py

"""Sends one message over SMTP with the standard library, off the event loop."""

import asyncio
import smtplib
import socket
import ssl
from email import policy
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Optional

from app.domain.email.models import EmailSettings, OutboundEmail, SmtpSecurity
from app.domain.email.transport import EmailDeliveryError, EmailTransport

TIMEOUT_SECONDS = 20

# RFC 5322 line limit, so a long List-Unsubscribe URL stays one plain header instead of encoded words
MAIL_POLICY = policy.SMTP.clone(max_line_length=998)


def build_message(settings: EmailSettings, email: OutboundEmail) -> EmailMessage:
    """The MIME message: plain text, with an HTML alternative when there is one."""
    message = EmailMessage(policy=MAIL_POLICY)
    message["Subject"] = email.subject
    message["From"] = formataddr((settings.from_name or "", settings.from_address or ""))
    message["To"] = email.to_address
    reply_to = email.reply_to or settings.reply_to
    if reply_to:
        message["Reply-To"] = reply_to
    domain = (settings.from_address or "localhost").rsplit("@", 1)[-1]
    message["Message-ID"] = make_msgid(domain=domain)
    if email.unsubscribe_url:
        # One-click unsubscribe (RFC 8058), which large mailbox providers require of notification mail
        message["List-Unsubscribe"] = f"<{email.unsubscribe_url}>"
        message["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    message.set_content(email.text_body)
    if email.html_body:
        message.add_alternative(email.html_body, subtype="html")
    return message


def describe_error(error: Exception, settings: EmailSettings) -> str:
    """A short reason a super admin can act on, without credentials or message content."""
    where = f"{settings.smtp_host}:{settings.smtp_port}"
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return f"Login refused by {where} ({error.smtp_code}); check the username and password"
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        codes = sorted({code for code, _ in error.recipients.values()})
        return f"Recipient refused by {where} ({', '.join(str(c) for c in codes)})"
    if isinstance(error, smtplib.SMTPSenderRefused):
        return f"Sender address refused by {where} ({error.smtp_code}); check the From address is verified"
    if isinstance(error, smtplib.SMTPResponseException):
        text = error.smtp_error.decode(errors="replace") if isinstance(error.smtp_error, bytes) else str(error.smtp_error)
        return f"{where} answered {error.smtp_code}: {text[:160]}"
    if isinstance(error, smtplib.SMTPServerDisconnected):
        return f"{where} closed the connection"
    if isinstance(error, ssl.SSLError):
        return f"TLS failed with {where}; check the Security setting"
    if isinstance(error, ConnectionRefusedError):
        return f"Connection refused by {where}; check the host and port"
    if isinstance(error, (TimeoutError, socket.timeout)):
        return f"No answer from {where} within {TIMEOUT_SECONDS} seconds"
    if isinstance(error, socket.gaierror):
        return f"Host {settings.smtp_host} not found"
    if isinstance(error, OSError):
        return f"Could not reach {where} ({type(error).__name__})"
    return f"Sending through {where} failed ({type(error).__name__})"


class SmtpTransport(EmailTransport):
    async def send(self, settings: EmailSettings, password: Optional[str], email: OutboundEmail) -> None:
        message = build_message(settings, email)
        try:
            await asyncio.to_thread(self._send_sync, settings, password, message)
        except Exception as e:
            raise EmailDeliveryError(describe_error(e, settings)) from e

    @staticmethod
    def _send_sync(settings: EmailSettings, password: Optional[str], message: EmailMessage) -> None:
        host, port = settings.smtp_host or "", settings.smtp_port
        context = ssl.create_default_context()
        if settings.smtp_security is SmtpSecurity.TLS:
            client: smtplib.SMTP = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT_SECONDS, context=context)
        else:
            client = smtplib.SMTP(host, port, timeout=TIMEOUT_SECONDS)
        with client:
            client.ehlo()
            if settings.smtp_security is SmtpSecurity.STARTTLS:
                client.starttls(context=context)
                client.ehlo()
            if settings.smtp_username:
                client.login(settings.smtp_username, password or "")
            client.send_message(message)
