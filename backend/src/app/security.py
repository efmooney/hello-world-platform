"""Password hashing, verification tokens and HS256 JWTs using only the standard library."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# ---- passwords -------------------------------------------------------------

def hash_password(password: str, iterations: int) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), _unb64(salt), int(iterations))
        return hmac.compare_digest(calc, _unb64(digest))
    except (ValueError, TypeError):
        return False


# ---- email verification tokens (only the hash is stored) --------------------

def new_verification_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---- JWT (HS256) ------------------------------------------------------------

def _sign(signing_input: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256).digest())


def create_access_token(user_id: int, role: str, secret: str, ttl_seconds: int) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": str(user_id), "role": role, "iat": now, "exp": now + ttl_seconds}
    signing_input = (
        f"{_b64(json.dumps(header, separators=(',', ':')).encode())}."
        f"{_b64(json.dumps(payload, separators=(',', ':')).encode())}"
    )
    return f"{signing_input}.{_sign(signing_input, secret)}"


def decode_access_token(token: str, secret: str) -> dict | None:
    """Return the payload if the signature and expiry are valid, otherwise None."""
    try:
        header_b64, payload_b64, signature = token.split(".")
        header = json.loads(_unb64(header_b64))
        if header.get("alg") != "HS256":  # never accept "none" or other algorithms
            return None
        expected = _sign(f"{header_b64}.{payload_b64}", secret)
        if not hmac.compare_digest(expected, signature):
            return None
        payload = json.loads(_unb64(payload_b64))
        if int(payload["exp"]) < int(time.time()):
            return None
        return payload
    except (ValueError, KeyError, TypeError):
        return None
