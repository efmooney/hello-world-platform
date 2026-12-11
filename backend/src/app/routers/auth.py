import time

from fastapi import APIRouter, Depends, HTTPException

from ..config import Settings
from ..db import EmailTaken, UserRepo
from ..deps import current_user, get_repo, get_settings
from ..email import send_verification_email
from ..schemas import LoginIn, RegisterIn, ResendIn, VerifyIn
from ..security import (
    create_access_token,
    hash_password,
    hash_token,
    new_verification_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_dummy_hash: str | None = None  # used to keep login timing similar for unknown emails


def _public(user: dict) -> dict:
    return {
        "id": user["id"],
        "email": user["email"],
        "display_name": user["display_name"],
        "role": user["role"],
        "is_verified": bool(user["is_verified"]),
    }


@router.post("/register", status_code=201)
async def register(
    body: RegisterIn,
    settings: Settings = Depends(get_settings),
    repo: UserRepo = Depends(get_repo),
):
    email = body.email.strip().lower()
    token = new_verification_token()
    role = "admin" if email in settings.admin_emails else "user"
    try:
        await repo.create(
            email=email,
            display_name=body.display_name.strip(),
            password_hash=hash_password(body.password, settings.pbkdf2_iterations),
            role=role,
            verify_hash=hash_token(token),
            verify_expires=int(time.time()) + settings.verify_ttl_seconds,
        )
    except EmailTaken:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    await send_verification_email(email, token)
    result = {"message": "Account created. Check your email to verify your address."}
    if settings.expose_verification_token:  # dev convenience only
        result["verification_token"] = token
    return result


@router.post("/verify")
async def verify(body: VerifyIn, repo: UserRepo = Depends(get_repo)):
    user = await repo.get_by_verify_hash(hash_token(body.token))
    if user is None or user["verify_expires"] < int(time.time()):
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")
    await repo.mark_verified(user["id"])
    return {"message": "Email verified. You can now log in."}


@router.post("/resend-verification")
async def resend_verification(
    body: ResendIn,
    settings: Settings = Depends(get_settings),
    repo: UserRepo = Depends(get_repo),
):
    # Same response whether or not the account exists, so emails can't be enumerated.
    user = await repo.get_by_email(body.email.strip().lower())
    result = {"message": "If that account exists and is unverified, a new email has been sent."}
    if user is not None and not user["is_verified"]:
        token = new_verification_token()
        await repo.set_verification(
            user["id"], hash_token(token), int(time.time()) + settings.verify_ttl_seconds
        )
        await send_verification_email(user["email"], token)
        if settings.expose_verification_token:
            result["verification_token"] = token
    return result


@router.post("/login")
async def login(
    body: LoginIn,
    settings: Settings = Depends(get_settings),
    repo: UserRepo = Depends(get_repo),
):
    global _dummy_hash
    user = await repo.get_by_email(body.email.strip().lower())
    if user is None:
        if _dummy_hash is None:
            _dummy_hash = hash_password("not-a-real-password", settings.pbkdf2_iterations)
        verify_password(body.password, _dummy_hash)
        ok = False
    else:
        ok = verify_password(body.password, user["password_hash"])
    if not ok:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user["is_verified"]:
        raise HTTPException(status_code=403, detail="Email address not verified")
    token = create_access_token(
        user["id"], user["role"], settings.jwt_secret, settings.token_ttl_seconds
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.token_ttl_seconds,
    }


@router.get("/me")
async def me(user: dict = Depends(current_user)):
    return _public(user)
