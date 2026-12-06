"""Safe outreach test-sending module — hard-blocked from emailing real startup founders."""

from __future__ import annotations

from email.message import EmailMessage
import re
import smtplib

from .config import Settings
from .schemas import EmailDraft


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def build_eml_preview(draft: EmailDraft, recipient_display: str, sender_label: str = "you@reachmap.local") -> str:
    """Create a standard RFC-2822 .eml preview string."""
    return (
        f"From: {sender_label}\n"
        f"To: {recipient_display}\n"
        f"Subject: {draft.subject}\n"
        f"X-ReachMap-Safety: Test-Mode-Only\n"
        f"Content-Type: text/plain; charset=utf-8\n\n"
        f"{draft.body}\n"
    )


def validate_safe_test_recipient(
    recipient: str,
    blocked_startup_domains: set[str],
    allowlist: tuple[str, ...] | set[str] = (),
) -> str:
    """Ensure live SMTP sends NEVER target curated startup domains/subdomains or unallowlisted recipients."""
    cleaned = recipient.strip().lower()
    if not EMAIL_RE.match(cleaned):
        raise ValueError("Please enter a valid test email address (your own email).")
    domain = cleaned.split("@", 1)[1]
    for blocked in blocked_startup_domains:
        b = blocked.strip().lower().lstrip(".")
        if b and (domain == b or domain.endswith(f".{b}")):
            raise ValueError(
                f"Safety block: cannot send real emails to startup domain or subdomain '{domain}' "
                "during the assignment. Use your own personal test email address instead."
            )
    normalized_allowlist = {a.strip().lower() for a in allowlist if a.strip()}
    if normalized_allowlist and cleaned not in normalized_allowlist:
        raise ValueError(
            f"Safety allowlist block: recipient '{cleaned}' is not in server TEST_RECIPIENT_ALLOWLIST."
        )
    return cleaned


def send_via_smtp_self(
    draft: EmailDraft,
    recipient: str,
    blocked_startup_domains: set[str],
    settings: Settings,
) -> str:
    """Send a single test email strictly to an allowlisted test address via server-configured SMTP."""
    if settings.public_demo_mode or not settings.allow_smtp_self:
        raise ValueError(
            "Live SMTP sending is disabled unless ALLOW_LOCAL_SMTP_SELF=1 and "
            "REACHMAP_PUBLIC_DEMO_MODE=0 are explicitly configured. Use Simulated Outbox instead."
        )
    if not settings.test_recipient_allowlist:
        raise ValueError(
            "Server TEST_RECIPIENT_ALLOWLIST must be configured before live SMTP test sending is allowed."
        )

    safe_to = validate_safe_test_recipient(
        recipient=recipient,
        blocked_startup_domains=blocked_startup_domains,
        allowlist=settings.test_recipient_allowlist,
    )

    host = settings.smtp_host.strip()
    port = settings.smtp_port
    user = settings.smtp_user.strip()
    password = settings.smtp_password.strip()

    if not host or not user or not password:
        raise ValueError(
            "Server SMTP environment variables are not configured. Use Simulated Outbox mode "
            "(zero config, zero credentials) or configure SMTP_* and TEST_RECIPIENT_ALLOWLIST locally."
        )

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = safe_to
    msg["Subject"] = f"[ReachMap Test Send] {draft.subject}"
    msg.set_content(
        f"[Safe Test Send for {draft.founder_name} ({draft.company})]\n\n"
        f"{draft.body}"
    )

    with smtplib.SMTP(host, port, timeout=12) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)

    return safe_to
