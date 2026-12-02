"""FastAPI dependencies for the portal module.

Members are not staff users: a member token carries sub="member:<id>"
and only ever opens the portal's own endpoints. Staff tokens (whose
sub is a user UUID) are rejected here, and member tokens are rejected
by the staff dependency in the users module, so the two kinds of
login can never be mixed up.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.core.errors import UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import SessionDep
from app.modules.members import repositories
from app.modules.members.models import Member, MemberStatus

__all__ = ["CurrentMember", "SessionDep", "get_current_member"]

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/portal/login", auto_error=False
)


async def get_current_member(
    session: SessionDep,
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> Member:
    credentials_error = UnauthorizedError("Could not validate credentials")
    if not token:
        raise credentials_error
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_error
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.startswith("member:"):
        raise credentials_error
    try:
        member_id = int(sub.split(":", 1)[1])
    except (ValueError, IndexError):
        raise credentials_error from None
    member = await repositories.get_member_by_id(session, member_id)
    if member is not None and int(payload.get("ver") or 0) != member.token_version:
        raise credentials_error
    if (
        member is None
        or member.status != MemberStatus.active
        or not member.is_active
    ):
        raise credentials_error
    return member


CurrentMember = Annotated[Member, Depends(get_current_member)]
