"""FastAPI dependencies for the reminders module.

The aliases are defined where they belong — the database session in
app.db.session and the signed-in staff checks in the users module —
and are gathered here so the reminders controllers import everything
they need from their own module.
"""

from app.db.session import SessionDep
from app.modules.users.dependencies import AdminOrManagerUser

__all__ = ["AdminOrManagerUser", "SessionDep"]
