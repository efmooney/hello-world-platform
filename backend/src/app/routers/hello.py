from fastapi import APIRouter, Depends, Path

from ..deps import admin_user, current_user
from ..schemas import GreetIn

router = APIRouter(prefix="/hello", tags=["hello"])


def _name(user: dict) -> str:
    return user["display_name"] or user["email"]


@router.get("")
async def hello_public():
    """Open to everyone."""
    return {"message": "Hello, World!", "access": "public"}


@router.get("/greet/{name}")
async def hello_name(name: str = Path(min_length=1, max_length=50, pattern=r"^[\w .'-]+$")):
    """Open to everyone; greets whoever is named in the URL."""
    return {"message": f"Hello, {name}!", "access": "public"}


@router.get("/me")
async def hello_me(user: dict = Depends(current_user)):
    """Requires a valid login (verified user)."""
    return {"message": f"Hello, {_name(user)}! You are logged in.", "access": "user"}


@router.post("/custom")
async def hello_custom(body: GreetIn, user: dict = Depends(current_user)):
    """Requires a valid login; uses your own greeting."""
    return {"message": f"{body.greeting.strip()}, {_name(user)}!", "access": "user"}


@router.get("/admin")
async def hello_admin(user: dict = Depends(admin_user)):
    """Requires the admin role."""
    return {"message": f"Hello, Admin {_name(user)}!", "access": "admin"}
