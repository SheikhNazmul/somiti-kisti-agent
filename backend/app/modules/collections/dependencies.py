"""FastAPI dependencies for the collections module.

The aliases are defined where they belong — the database session in
app.db.session and the signed-in user checks in the users module — and
are gathered here so the collections controllers import everything they
need from their own module.
"""

from app.db.session import SessionDep
from app.modules.users.dependencies import (
    AdminOrManagerUser,
    CurrentUser,
)

__all__ = ["AdminOrManagerUser", "CurrentUser", "SessionDep"]
