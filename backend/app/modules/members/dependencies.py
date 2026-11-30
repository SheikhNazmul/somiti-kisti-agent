"""FastAPI dependencies for the members module.

The aliases are defined where they belong — the database session in
app.db.session and the signed-in user checks in the users module — and
are gathered here so the members controllers import everything they need
from their own module.
"""

from app.db.session import SessionDep
from app.modules.users.dependencies import (
    AdminOrManagerUser,
    AdminUser,
    CurrentUser,
)

__all__ = ["AdminOrManagerUser", "AdminUser", "CurrentUser", "SessionDep"]
