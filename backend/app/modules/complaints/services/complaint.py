from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.modules.complaints import repositories
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.complaints.schemas import ComplaintCreate, ComplaintOut
from app.modules.members import repositories as member_repositories
from app.modules.members.models import Member
from app.modules.users.models import User

__all__ = [
    "create_complaint",
    "list_all",
    "list_mine",
    "resolve_complaint",
]


async def _to_out(
    session: AsyncSession, complaint: Complaint
) -> ComplaintOut:
    out = ComplaintOut.model_validate(complaint)
    member = await member_repositories.get_member_by_id(
        session, complaint.member_id
    )
    if member is not None:
        out.member_name = member.full_name
        out.member_phone = member.phone
    return out


async def create_complaint(
    session: AsyncSession, member: Member, data: ComplaintCreate
) -> ComplaintOut:
    complaint = await repositories.create_complaint(
        session, member.id, data.message.strip()
    )
    return await _to_out(session, complaint)


async def list_mine(
    session: AsyncSession, member: Member
) -> list[ComplaintOut]:
    rows = await repositories.list_member_complaints(session, member.id)
    return [await _to_out(session, row) for row in rows]


async def list_all(session: AsyncSession) -> list[ComplaintOut]:
    rows = await repositories.list_complaints(session)
    return [await _to_out(session, row) for row in rows]


async def resolve_complaint(
    session: AsyncSession, staff: User, complaint_id: int
) -> ComplaintOut:
    complaint = await repositories.get_complaint(session, complaint_id)
    if complaint is None:
        raise NotFoundError("Complaint not found")
    if complaint.status == ComplaintStatus.resolved:
        raise ConflictError("This complaint is already resolved")
    complaint.status = ComplaintStatus.resolved
    complaint.resolved_by = staff.id
    complaint.resolved_at = datetime.now(timezone.utc)
    await session.flush()
    return await _to_out(session, complaint)
