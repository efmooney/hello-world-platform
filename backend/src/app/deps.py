from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, load_settings
from .db import D1Executor, UserRepo
from .security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return load_settings(request.scope.get("env"))


def get_repo(request: Request) -> UserRepo:
    return UserRepo(D1Executor(request.scope["env"].DB))


async def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
    repo: UserRepo = Depends(get_repo),
) -> dict:
    """Valid bearer token + existing, email-verified user. Role is read from the DB, not the token."""
    unauthorized = HTTPException(
        status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"}
    )
    if creds is None:
        raise unauthorized
    payload = decode_access_token(creds.credentials, settings.jwt_secret)
    if payload is None:
        raise unauthorized
    user = await repo.get_by_id(int(payload["sub"]))
    if user is None:
        raise unauthorized
    if not user["is_verified"]:
        raise HTTPException(status_code=403, detail="Email address not verified")
    return user


async def admin_user(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
