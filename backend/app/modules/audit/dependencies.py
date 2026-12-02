"""FastAPI dependencies for the audit module: the shared session
and staff checks, gathered here per the module pattern."""

from app.db.session import SessionDep
from app.modules.users.dependencies import AdminUser

__all__ = ["AdminUser", "SessionDep"]
