from fastapi import APIRouter

from app.modules.audit import services as audit_services
from app.modules.complaints import services
from app.modules.complaints.dependencies import (
    AdminOrManagerUser,
    CurrentMember,
    SessionDep,
)
from app.modules.complaints.schemas import ComplaintCreate, ComplaintOut

__all__ = ["complaints_router", "portal_complaints_router"]

portal_complaints_router = APIRouter(prefix="/portal", tags=["portal"])
complaints_router = APIRouter(prefix="/complaints", tags=["complaints"])


@portal_complaints_router.post(
    "/complaints", response_model=ComplaintOut, status_code=201
)
async def create_complaint(
    session: SessionDep, member: CurrentMember, data: ComplaintCreate
):
    """A member sends a written complaint to the office from his portal."""
    return await services.create_complaint(session, member, data)


@portal_complaints_router.get(
    "/complaints", response_model=list[ComplaintOut]
)
async def my_complaints(session: SessionDep, member: CurrentMember):
    """The member's own complaints, with their status."""
    return await services.list_mine(session, member)


@complaints_router.get("", response_model=list[ComplaintOut])
async def list_complaints(
    session: SessionDep, staff: AdminOrManagerUser
):
    """Every complaint, newest first — office staff only."""
    return await services.list_all(session)


@complaints_router.post(
    "/{complaint_id}/resolve", response_model=ComplaintOut
)
async def resolve_complaint(
    session: SessionDep, staff: AdminOrManagerUser, complaint_id: int
):
    """Mark a complaint resolved once the office has acted on it."""
    result = await services.resolve_complaint(session, staff, complaint_id)
    await audit_services.record(
        session, staff, "complaint.resolve", "complaint", complaint_id
    )
    return result
