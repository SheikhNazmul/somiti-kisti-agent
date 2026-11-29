"""FastAPI dependencies for the loans module.

The aliases are defined where they belong — the database session in
app.db.session and the signed-in user checks in the users module — and
are gathered here so the loans controllers import everything they need
from their own module.
"""

from app.db.session import SessionDep
from app.modules.users.dependencies import AdminUser, CurrentUser

__all__ = ["AdminUser", "CurrentUser", "SessionDep"]
