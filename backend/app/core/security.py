import contextlib
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_hasher = PasswordHasher()

ALGORITHM = "HS256"

# Verified against when the account doesn't exist, so unknown-email and
# wrong-password logins take the same time (no user enumeration via timing).
_DUMMY_HASH = PasswordHasher().hash("dummy-timing-equalizer")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def dummy_verify(password: str) -> None:
    """Burn the same time as a real argon2 verification, always failing."""
    with contextlib.suppress(VerifyMismatchError):
        _hasher.verify(_DUMMY_HASH, password)


def create_access_token(user_id: UUID) -> tuple[str, int]:
    """Returns (token, expires_in_seconds)."""
    settings = get_settings()
    expires_in = settings.access_token_expire_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
        "iss": "cortex",
    }
    return jwt.encode(payload, settings.auth_secret, algorithm=ALGORITHM), expires_in


def decode_access_token(token: str) -> UUID:
    """Returns the user id. Raises jwt.InvalidTokenError on any problem."""
    payload = jwt.decode(
        token,
        get_settings().auth_secret,
        algorithms=[ALGORITHM],
        issuer="cortex",
        options={"require": ["sub", "exp"]},
    )
    return UUID(payload["sub"])
