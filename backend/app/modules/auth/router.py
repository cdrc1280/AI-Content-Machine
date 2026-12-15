from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response

from app.modules.auth import service
from app.modules.auth.schemas import AuthState, Device, NewPassword, Password, PasswordChange

COOKIE = "acm_session"
SessionCookie = Annotated[str | None, Cookie(alias=COOKIE)]
UserAgent = Annotated[str, Header(include_in_schema=False)]

router = APIRouter(prefix="/auth", tags=["auth"])


def require_owner(session: SessionCookie = None) -> None:
    if not service.is_valid(session):
        raise HTTPException(401, "Sign in first")


@router.get("/state")
def auth_state(session: SessionCookie = None) -> AuthState:
    return AuthState(needs_setup=service.needs_setup(), signed_in=service.is_valid(session))


@router.post("/setup", status_code=204)
def setup(body: NewPassword, response: Response, user_agent: UserAgent = "") -> None:
    _set_cookie(response, service.set_first_password(body.password, user_agent))


@router.post("/login", status_code=204)
def login(body: Password, response: Response, user_agent: UserAgent = "") -> None:
    _set_cookie(response, service.login(body.password, user_agent))


@router.post("/logout", status_code=204)
def logout(response: Response, session: SessionCookie = None) -> None:
    service.logout(session)
    response.delete_cookie(COOKIE)


@router.put("/password", status_code=204, dependencies=[Depends(require_owner)])
def change_password(body: PasswordChange, response: Response, user_agent: UserAgent = "") -> None:
    _set_cookie(response, service.change_password(body.current, body.new, user_agent))


@router.get("/devices", dependencies=[Depends(require_owner)])
def read_devices(session: SessionCookie = None) -> list[Device]:
    return service.list_devices(session)


@router.delete("/devices/{device_id}", status_code=204, dependencies=[Depends(require_owner)])
def sign_out_device(device_id: int) -> None:
    service.sign_out_device(device_id)


@router.post("/devices/sign-out-others", status_code=204, dependencies=[Depends(require_owner)])
def sign_out_others(session: SessionCookie = None) -> None:
    service.sign_out_others(session)


def _set_cookie(response: Response, token: str) -> None:
    # Lax, not Strict: the browser must send it when Google redirects back after connecting YouTube.
    response.set_cookie(COOKIE, token, max_age=service.SESSION_DAYS * 86400, httponly=True, samesite="lax")
