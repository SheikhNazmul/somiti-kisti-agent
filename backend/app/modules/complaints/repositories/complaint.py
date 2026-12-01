from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.complaints.models import Complaint

__all__ = [
    "create_complaint",
    "get_complaint",
    "list_complaints",
    "list_member_complaints",
]


async def create_complaint(
    session: AsyncSession, member_id: int, message: str
) -> Complaint:
    complaint = Complaint(member_id=member_id, message=message)
    session.add(complaint)
    await session.flush()
    await session.refresh(complaint)
    return complaint


async def list_member_complaints(
    session: AsyncSession, member_id: int
) -> list[Complaint]:
    result = await session.scalars(
        select(Complaint)
        .where(Complaint.member_id == member_id)
        .order_by(Complaint.id.desc())
    )
    return list(result)


async def list_complaints(
    session: AsyncSession, limit: int = 200
) -> list[Complaint]:
    result = await session.scalars(
        select(Complaint).order_by(Complaint.id.desc()).limit(limit)
    )
    return list(result)


async def get_complaint(
    session: AsyncSession, complaint_id: int
) -> Complaint | None:
    return await session.get(Complaint, complaint_id)
