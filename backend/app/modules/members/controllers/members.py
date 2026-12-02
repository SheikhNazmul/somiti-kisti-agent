from fastapi import APIRouter, Query, status

from app.modules.audit import services as audit_services
from app.modules.members import services
from app.modules.members.models import AccountType, Member, MemberStatus
from app.modules.members.schemas import (
    AccountTypeUpdate,
    MemberAdminOut,
    MemberBalanceOut,
    MemberCreate,
    MemberOut,
    MemberUpdate,
)
from app.modules.users.models import User, UserRole
from app.modules.members.dependencies import (
    AdminOrManagerUser,
    AdminUser,
    CurrentUser,
    SessionDep,
)

members_router = APIRouter(prefix="/members", tags=["members"])


def _member_out(member: Member, user: User) -> dict:
    """Serialize a member for this caller: only admins see the NID."""
    schema = MemberAdminOut if user.role == UserRole.admin else MemberOut
    return schema.model_validate(member).model_dump()


@members_router.post("", status_code=status.HTTP_201_CREATED)
async def create_member(
    data: MemberCreate, session: SessionDep, actor: AdminOrManagerUser
):
    # An admin's member is active at once; a manager's is a proposal
    # that waits for an admin's approval (see the service).
    member = await services.create_member(session, actor, data)
    await audit_services.record(
        session,
        actor,
        "member.create",
        "member",
        member.id,
        {
            "area_id": data.area_id,
            "account_type": str(
                getattr(data.account_type, "value", data.account_type)
            ),
        },
    )
    return _member_out(member, actor)


@members_router.get("")
async def list_members(
    session: SessionDep,
    current_user: CurrentUser,
    search: str | None = None,
    area_id: int | None = None,
    account_type: AccountType | None = None,
    status_filter: MemberStatus | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    members = await services.list_members(
        session,
        search=search,
        area_id=area_id,
        account_type=account_type,
        limit=limit,
        offset=offset,
        status=status_filter,
        viewer=current_user,
    )
    return [_member_out(member, current_user) for member in members]


@members_router.post("/{member_id}/approve")
async def approve_member(
    member_id: int, session: SessionDep, admin: AdminUser
):
    member = await services.approve_member(session, member_id)
    await audit_services.record(
        session, admin, "member.approve", "member", member_id
    )
    return _member_out(member, admin)


@members_router.post("/{member_id}/reject")
async def reject_member(
    member_id: int, session: SessionDep, admin: AdminUser
):
    member = await services.reject_member(session, member_id)
    await audit_services.record(
        session, admin, "member.reject", "member", member_id
    )
    return _member_out(member, admin)


@members_router.get("/{member_id}")
async def get_member(
    member_id: int, session: SessionDep, current_user: CurrentUser
):
    member = await services.get_member(session, member_id, viewer=current_user)
    return _member_out(member, current_user)


@members_router.patch("/{member_id}")
async def update_member(
    member_id: int, data: MemberUpdate, session: SessionDep, admin: AdminUser
):
    member = await services.update_member(session, member_id, data)
    await audit_services.record(
        session,
        admin,
        "member.update",
        "member",
        member_id,
        {"fields": sorted(data.model_fields_set)},
    )
    return _member_out(member, admin)


@members_router.delete(
    "/{member_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_member(
    member_id: int, session: SessionDep, admin: AdminUser
) -> None:
    await services.delete_member(session, member_id)
    await audit_services.record(
        session, admin, "member.delete", "member", member_id
    )


@members_router.patch("/{member_id}/account-type")
async def change_account_type(
    member_id: int,
    data: AccountTypeUpdate,
    session: SessionDep,
    admin: AdminUser,
):
    member = await services.change_account_type(
        session, member_id, data.account_type
    )
    return _member_out(member, admin)


@members_router.get("/{member_id}/balance", response_model=MemberBalanceOut)
async def get_balance(
    member_id: int, session: SessionDep, current_user: CurrentUser
):
    return await services.get_balance(session, member_id, viewer=current_user)
