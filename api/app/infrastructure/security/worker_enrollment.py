# api/app/infrastructure/security/worker_enrollment.py

"""Minting and verification for worker enrollment credentials and poll tokens.

Both are high-entropy machine secrets stored as a SHA-256 hash. The hash is the
lookup key, so a presented secret resolves in one indexed read.
"""

import hashlib
import secrets

CREDENTIAL_PREFIX = "shswrk_"
POLL_TOKEN_PREFIX = "shspoll_"

_ENTROPY_BYTES = 32


def _mint(prefix: str) -> str:
    return f"{prefix}{secrets.token_urlsafe(_ENTROPY_BYTES)}"


def mint_credential() -> str:
    """The long-lived, revocable secret a worker keeps after approval."""
    return _mint(CREDENTIAL_PREFIX)


def mint_poll_token() -> str:
    """The secret a pending worker polls its enrollment request with."""
    return _mint(POLL_TOKEN_PREFIX)


def hash_secret(secret: str) -> str:
    """SHA-256 hex of the presented secret; the stored lookup key."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def looks_like_credential(value: str) -> bool:
    """Whether a presented value is an enrollment credential rather than the shared secret."""
    return value.startswith(CREDENTIAL_PREFIX)
