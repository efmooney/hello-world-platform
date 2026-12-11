import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    jwt_secret: str
    token_ttl_seconds: int = 3600
    verify_ttl_seconds: int = 24 * 3600
    allowed_origin: str = "*"
    admin_emails: tuple = ()
    expose_verification_token: bool = False
    pbkdf2_iterations: int = 100_000


def read_env(env, key: str, default: str = "") -> str:
    """Read a Worker binding/var/secret, falling back to os.environ (local runs, tests)."""
    value = getattr(env, key, None) if env is not None else None
    if value is None:
        value = os.environ.get(key)
    return default if value is None else str(value)


def load_settings(env) -> Settings:
    secret = read_env(env, "JWT_SECRET")
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET must be set and at least 32 characters long")
    admins = tuple(
        e.strip().lower() for e in read_env(env, "ADMIN_EMAILS").split(",") if e.strip()
    )
    return Settings(
        jwt_secret=secret,
        allowed_origin=read_env(env, "ALLOWED_ORIGIN", "*"),
        admin_emails=admins,
        expose_verification_token=read_env(env, "EXPOSE_VERIFICATION_TOKEN").lower() == "true",
    )
