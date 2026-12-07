import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_PASSWORD_HASHER = PasswordHasher()
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    candidate_hash = password_hash or _DUMMY_PASSWORD_HASH
    try:
        verified = _PASSWORD_HASHER.verify(candidate_hash, password)
    except (InvalidHashError, VerificationError):
        return False
    return bool(password_hash and verified)
