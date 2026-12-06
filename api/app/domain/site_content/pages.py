# api/app/domain/site_content/pages.py

"""Custom public pages: rules for their addresses."""

import re

PAGES_ROW = "pages"

PAGE_WIDTHS = ("narrow", "standard", "wide")
COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
SLUG_MAX = 60
TITLE_MAX = 80
DESCRIPTION_MAX = 300
BODY_MAX = 100_000

# Top-level UI routes and files a page address may not take.
RESERVED_SLUGS = frozenset(
    {
        "about", "ai-prompts", "api", "audio", "audit", "auth", "comfyui", "compliance", "contact",
        "dashboard", "docs", "files", "images", "infrastructure", "instances", "login",
        "logout", "notifications", "organization", "organizations", "pricing", "privacy", "providers",
        "register", "run", "secrets", "settings", "support", "terms", "workflows", "home", "pages",
        "static", "public", "admin", "forgot-password", "reset-password", "verify-email", "accept-invite", "unsubscribe",
    }
)


def is_safe_link(link: str) -> bool:
    """True for a link a page button may use: a site path, http(s) or mailto."""
    value = link.strip()
    return (value.startswith("/") and not value.startswith("//")) or bool(
        re.match(r"^(https?://|mailto:)", value, re.IGNORECASE)
    )


def is_valid_slug(slug: str) -> bool:
    """True when slug is a lowercase, hyphenated address that no built-in route uses."""
    return len(slug) <= SLUG_MAX and bool(re.match(SLUG_PATTERN, slug)) and slug not in RESERVED_SLUGS
