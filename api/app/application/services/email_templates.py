# api/app/application/services/email_templates.py

"""Renders a message as plain text and a matching, simply styled HTML body."""

from dataclasses import dataclass
from html import escape
from typing import Optional, Sequence, Tuple


@dataclass(frozen=True)
class RenderedEmail:
    subject: str
    text: str
    html: str


def render_email(
    subject: str,
    paragraphs: Sequence[str],
    action: Optional[Tuple[str, str]] = None,
    footer: Optional[str] = None,
    footer_links: Sequence[Tuple[str, str]] = (),
) -> RenderedEmail:
    """One heading, its paragraphs, an optional (label, url) button, an optional footer line and footer links."""
    text_parts = [subject, "", *paragraphs]
    if action:
        text_parts += ["", f"{action[0]}: {action[1]}"]
    if footer or footer_links:
        text_parts += ["", "--"]
    if footer:
        text_parts.append(footer)
    text_parts += [f"{label}: {url}" for label, url in footer_links]
    body = "".join(f'<p style="margin:0 0 16px">{escape(p)}</p>' for p in paragraphs)
    if action:
        body += (
            f'<p style="margin:24px 0"><a href="{escape(action[1], quote=True)}" '
            'style="background:#111827;color:#ffffff;padding:12px 20px;border-radius:6px;'
            f'text-decoration:none;display:inline-block">{escape(action[0])}</a></p>'
        )
    links = " &middot; ".join(
        f'<a href="{escape(url, quote=True)}" style="color:#6b7280">{escape(label)}</a>' for label, url in footer_links
    )
    foot_parts = [escape(footer)] if footer else []
    if links:
        foot_parts.append(links)
    foot = (
        f'<p style="margin:32px 0 0;color:#6b7280;font-size:12px">{"<br>".join(foot_parts)}</p>' if foot_parts else ""
    )
    html = (
        '<!doctype html><html><body style="margin:0;padding:24px;background:#f3f4f6;'
        'font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#111827;font-size:15px;line-height:1.5">'
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;padding:32px;border-radius:8px">'
        f'<h1 style="margin:0 0 20px;font-size:20px">{escape(subject)}</h1>{body}{foot}</div></body></html>'
    )
    return RenderedEmail(subject=subject, text="\n".join(text_parts), html=html)
