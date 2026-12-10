"""Server-side administration; Apps must strip client-supplied identity headers."""
import os

from fastapi import HTTPException, Request

from .appconfig import load_config


def require_admin(request: Request) -> None:
    """Demo mode explicitly allows everyone; production defaults to deny."""
    if load_config()["demoMode"]:
        return
    who = (request.headers.get("x-forwarded-email")
           or request.headers.get("x-forwarded-preferred-username") or "").casefold()
    admins = {s.strip().casefold() for s in os.getenv("FINOPS_ADMINS", "").split(",") if s.strip()}
    if who and who in admins:
        return
    raise HTTPException(403, "Administrator allow-list required (FINOPS_ADMINS)")
