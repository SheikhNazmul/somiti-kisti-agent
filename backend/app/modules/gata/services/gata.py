import secrets
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today_dhaka
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.modules.gata import repositories
from app.modules.gata.models import (
    GataGroup,
    GataGroupStatus,
    GataMember,
    GataPayment,
    GataPayout,
)
from app.modules.gata.schemas import (
    GataGroupCreate,
    GataPaymentCreate,
    GataPayoutCreate,
    GataPayoutHistoryOut,
    GataPayoutOut,
    GataStatusOut,
)
from app.modules.members import repositories as member_repositories
from app.modules.members.models import AccountType, MemberStatus
from app.modules.users import repositories as user_repositories
from app.modules.users.dependencies import user_can_access_area
from app.modules.users.models import User


def choose_winner(candidates: list[GataMember]) -> GataMember:
    """Lottery: pick one member from those who have not won, using the
    operating system's cryptographic randomness — the draw cannot be
    predicted or reproduced from a seed."""
    return secrets.SystemRandom().choice(candidates)


async def get_group(session: AsyncSession, group_id: int) -> GataGroup:
    group = await repositories.get_group_by_id(session, group_id)
    if group is None:
        raise NotFoundError("Gata group not found")
    return group


async def current_round(session: AsyncSession, group: GataGroup) -> int:
    members = await repositories.list_members(session, group.id)
    winners = sum(1 for m in members if m.has_won)
    return min(winners + 1, group.total_slots)


async def create_group(
    session: AsyncSession, data: GataGroupCreate
) -> GataGroup:
    existing = await repositories.get_group_by_name(session, data.name)
    if existing is not None:
        raise ConflictError("A gata group with this name already exists")
    group = GataGroup(
        name=data.name,
        amount=data.amount,
        frequency=data.frequency,
        total_slots=data.total_slots,
        start_date=data.start_date,
        status=GataGroupStatus.forming,
    )
    await repositories.add_group(session, group)
    await session.refresh(group)
    return group


async def list_groups(
    session: AsyncSession,
    status: GataGroupStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[GataGroup]:
    return await repositories.list_groups(
        session, status=status, limit=limit, offset=offset
    )


async def add_member(
    session: AsyncSession, group_id: int, member_id: int
) -> GataMember:
    group = await get_group(session, group_id)
    if group.status != GataGroupStatus.forming:
        raise ConflictError(
            "Members can only be added while the group is forming"
        )
    member = await member_repositories.get_member_by_id(session, member_id)
    if member is None:
        raise NotFoundError("Member not found")
    if member.status != MemberStatus.active:
        raise ConflictError("This member is not approved yet")
    if member.account_type == AccountType.loan:
        raise ConflictError("A loan-only member cannot join a gata group")
    existing = await repositories.get_gata_member(
        session, group_id, member_id
    )
    if existing is not None:
        raise ConflictError("Member is already in this group")
    count = await repositories.count_members(session, group_id)
    if count >= group.total_slots:
        raise ConflictError("The group is full")
    gata_member = GataMember(
        group_id=group_id, member_id=member_id, position=count + 1
    )
    await repositories.add_gata_member(session, gata_member)
    await session.refresh(gata_member)
    return gata_member


async def start_group(session: AsyncSession, group_id: int) -> GataGroup:
    group = await get_group(session, group_id)
    if group.status != GataGroupStatus.forming:
        raise ConflictError("Only a forming group can be started")
    count = await repositories.count_members(session, group_id)
    if count != group.total_slots:
        raise ConflictError(
            f"Group is not full: {count} of {group.total_slots} members"
        )
    group.status = GataGroupStatus.running
    await session.flush()
    await session.refresh(group)
    return group


async def record_payment(
    session: AsyncSession,
    group_id: int,
    data: GataPaymentCreate,
    current_user: User,
) -> GataPayment:
    group = await get_group(session, group_id)
    if group.status != GataGroupStatus.running:
        raise ConflictError(
            "Payments are only accepted in a running group"
        )
    gata_member = await repositories.get_gata_member(
        session, group_id, data.member_id
    )
    if gata_member is None:
        raise NotFoundError("Member is not in this group")
    member = await member_repositories.get_member_by_id(
        session, data.member_id
    )
    if member is None or not user_can_access_area(
        current_user, member.area_id
    ):
        raise ForbiddenError("You do not cover this member's area")
    round_now = await current_round(session, group)
    if data.round_number != round_now:
        raise ConflictError(
            f"Payments are only accepted for the current round ({round_now})"
        )
    existing = await repositories.get_payment(
        session, group_id, data.member_id, data.round_number
    )
    if existing is not None:
        raise ConflictError(
            f"Member has already paid for round {data.round_number}"
        )
    payment = GataPayment(
        group_id=group_id,
        member_id=data.member_id,
        round_number=data.round_number,
        amount=group.amount,
        paid_on=today_dhaka(),
        collected_by=current_user.id,
        payment_method=data.payment_method,
        transaction_id=data.transaction_id,
        sender_number=data.sender_number,
    )
    await repositories.add_payment(session, payment)
    await session.refresh(payment)
    return payment


async def payout(
    session: AsyncSession,
    group_id: int,
    data: GataPayoutCreate,
    current_user: User,
) -> GataPayoutOut:
    group = await repositories.get_group_for_update(session, group_id)
    if group is None:
        raise NotFoundError("Gata group not found")
    if group.status != GataGroupStatus.running:
        raise ConflictError("Payout is only possible in a running group")
    members = await repositories.list_members(session, group.id)
    round_now = await current_round(session, group)
    payments = await repositories.list_payments_for_round(
        session, group.id, round_now
    )
    paid_ids = {p.member_id for p in payments}
    unpaid = [m for m in members if m.member_id not in paid_ids]
    if unpaid:
        unpaid_by_id = await member_repositories.get_members_by_ids(
            session, [m.member_id for m in unpaid]
        )
        names = [
            unpaid_by_id[m.member_id].full_name
            if m.member_id in unpaid_by_id
            else str(m.member_id)
            for m in unpaid
        ]
        raise ConflictError(
            f"Cannot pay out round {round_now}: "
            f"these members have not paid: {', '.join(names)}"
        )
    candidates = [m for m in members if not m.has_won]
    if not candidates:
        raise ConflictError("Every member has already won")
    winner = choose_winner(candidates)
    winner.has_won = True
    winner.won_round = round_now
    if round_now >= group.total_slots:
        group.status = GataGroupStatus.completed
    await session.flush()
    member = await member_repositories.get_member_by_id(
        session, winner.member_id
    )
    # Record how the pot was handed over and who handed it over, so the
    # group's history can show it to every staff member afterwards.
    payout_row = GataPayout(
        group_id=group.id,
        round_number=round_now,
        winner_member_id=winner.member_id,
        amount=group.amount * group.total_slots,
        payment_method=data.payment_method,
        transaction_id=data.transaction_id,
        receiver_number=data.receiver_number,
        paid_by=current_user.id,
        paid_on=today_dhaka(),
        candidate_ids=[m.member_id for m in candidates],
        drawn_at=datetime.now(timezone.utc),
    )
    await repositories.add_payout(session, payout_row)
    role = getattr(current_user.role, "value", current_user.role)
    return GataPayoutOut(
        group_id=group.id,
        round_number=round_now,
        winner_member_id=winner.member_id,
        winner_name=member.full_name if member else "",
        payout_amount=payout_row.amount,
        group_status=group.status,
        payment_method=payout_row.payment_method,
        transaction_id=payout_row.transaction_id,
        receiver_number=payout_row.receiver_number,
        paid_by_name=current_user.full_name,
        paid_by_role=str(role),
        paid_on=payout_row.paid_on,
    )


async def list_payout_history(
    session: AsyncSession, group_id: int
) -> list[GataPayoutHistoryOut]:
    """Every won round, oldest first. Rounds won before payout recording
    existed still appear — with the payment fields empty, never invented."""
    group = await get_group(session, group_id)
    members = await repositories.list_members(session, group.id)
    payouts = {
        row.round_number: row
        for row in await repositories.list_payouts(session, group.id)
    }
    history: list[GataPayoutHistoryOut] = []
    won = sorted(
        (m for m in members if m.has_won and m.won_round is not None),
        key=lambda m: m.won_round,
    )
    # One query for every member this history names (winners and draw
    # candidates) and one for everyone who paid a round out — instead
    # of a query per round and per candidate.
    member_ids = {m.member_id for m in won}
    for payout_row in payouts.values():
        member_ids.update(payout_row.candidate_ids or [])
    members_by_id = await member_repositories.get_members_by_ids(
        session, member_ids
    )
    giver_ids = {
        row.paid_by for row in payouts.values() if row.paid_by is not None
    }
    givers = await user_repositories.get_users_by_ids(session, giver_ids)
    for gata_member in won:
        member = members_by_id.get(gata_member.member_id)
        row = payouts.get(gata_member.won_round)
        if row is None:
            history.append(
                GataPayoutHistoryOut(
                    round_number=gata_member.won_round,
                    winner_member_id=gata_member.member_id,
                    winner_name=member.full_name if member else "",
                    amount=group.amount * group.total_slots,
                    payment_method=None,
                    transaction_id=None,
                    receiver_number=None,
                    paid_by_name=None,
                    paid_by_role=None,
                    paid_on=None,
                )
            )
            continue
        giver = givers.get(row.paid_by) if row.paid_by is not None else None
        candidate_names = [
            members_by_id[cid].full_name if cid in members_by_id else str(cid)
            for cid in row.candidate_ids or []
        ]
        history.append(
            GataPayoutHistoryOut(
                round_number=row.round_number,
                winner_member_id=row.winner_member_id,
                winner_name=member.full_name if member else "",
                amount=row.amount,
                payment_method=row.payment_method,
                transaction_id=row.transaction_id,
                receiver_number=row.receiver_number,
                paid_by_name=giver.full_name if giver else None,
                paid_by_role=(
                    str(getattr(giver.role, "value", giver.role))
                    if giver
                    else None
                ),
                paid_on=row.paid_on,
                candidate_ids=row.candidate_ids,
                candidate_names=candidate_names,
                drawn_at=row.drawn_at,
            )
        )
    return history


async def get_status(
    session: AsyncSession, group_id: int
) -> GataStatusOut:
    group = await get_group(session, group_id)
    members = await repositories.list_members(session, group.id)
    round_now = await current_round(session, group)
    payments = await repositories.list_payments_for_round(
        session, group.id, round_now
    )
    paid_ids = {p.member_id for p in payments}
    unpaid = [m for m in members if m.member_id not in paid_ids]
    unpaid_by_id = await member_repositories.get_members_by_ids(
        session, [m.member_id for m in unpaid]
    )
    unpaid_names = [
        unpaid_by_id[m.member_id].full_name
        for m in unpaid
        if m.member_id in unpaid_by_id
    ]
    return GataStatusOut(
        group_id=group.id,
        status=group.status,
        current_round=round_now,
        total_rounds=group.total_slots,
        winners_count=sum(1 for m in members if m.has_won),
        paid_member_ids=sorted(paid_ids),
        unpaid_member_ids=[m.member_id for m in unpaid],
        unpaid_member_names=unpaid_names,
        not_won_member_ids=[m.member_id for m in members if not m.has_won],
    )
