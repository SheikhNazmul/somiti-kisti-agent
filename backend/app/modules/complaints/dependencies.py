"""FastAPI dependencies for the complaints module.

The aliases are defined where they belong — the database session in
app.db.session, the signed-in staff checks in the users module and the
signed-in member check in the portal module — and are gathered here so
the complaints controllers import everything they need from their own
module.
"""

from app.db.session import SessionDep
from app.modules.portal.dependencies import CurrentMember
from app.modules.users.dependencies import AdminOrManagerUser

__all__ = ["AdminOrManagerUser", "CurrentMember", "SessionDep"]
