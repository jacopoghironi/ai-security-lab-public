"""Password hashing through Python/OpenSSL scrypt, not custom cryptography."""

import hashlib
import hmac
import secrets

SCHEME = "scrypt-v1"
# OWASP fallback profile when Argon2id is unavailable: N=2^17, r=8, p=1.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 131072, 8, 1
MAX_PASSWORD_LENGTH = 128


def password_bytes(password: object, *, creating=False) -> bytes:
    if not isinstance(password, str) or not 1 <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError("Invalid password")
    if creating and (len(password) < 15 or not password.strip()):
        raise ValueError("Password must contain 15 to 128 characters")
    try:
        return password.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Invalid password") from None


def derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password, salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
        maxmem=256 * 1024 * 1024, dklen=32,
    )


def hash_password(password: str) -> tuple[bytes, bytes]:
    value = password_bytes(password, creating=True)
    salt = secrets.token_bytes(16)
    return salt, derive(value, salt)


def verify_password(password: bytes, salt: bytes, expected: bytes) -> bool:
    return hmac.compare_digest(derive(password, salt), expected)
