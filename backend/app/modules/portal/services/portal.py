from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dates import today_dhaka
from app.core.errors import ConflictError, UnauthorizedError, ValidationError
from app.core.security import hash_password, verify_password
from app.modules.areas import repositories as area_repositories
from app.integrations.llm.client import generate_reply
from app.modules.chat.schemas import ChatMessage
from app.modules.gata import services as gata_services
from app.modules.knowledge import services as knowledge_services
from app.modules.installments import services as installment_services
from app.modules.installments.schemas import InstallmentOut
from app.modules.loans import services as loan_services
from app.modules.loans.schemas import LoanOut
from app.modules.members import repositories as member_repositories
from app.modules.members import services as member_services
from app.modules.members.models import Member, MemberStatus
from app.modules.members.schemas import MemberOut
from app.modules.portal import repositories
from app.modules.portal.schemas import (
    PortalAiAsk,
    PortalAiReply,
    PortalChangePassword,
    PortalGroupOut,
    PortalLogin,
    PortalMeOut, PortalPaymentOut,
    PortalSetPassword,
    PortalWinningOut,
)

__all__ = [
    "ai_suggestion",
    "change_password",
    "login",
    "my_passbook",
    "set_password",
]


def _enum_value(value) -> str:
    return str(getattr(value, "value", value))


def _member_token(member: Member) -> str:
    """A JWT the staff dependency cannot accept: its subject is
    'member:<id>', not a user UUID, so a member token never opens a
    staff endpoint."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_EXPIRE_MINUTES
    )
    payload = {
        "sub": f"member:{member.id}",
        "kind": "member",
        "exp": expire,
        "ver": member.token_version,
    }
    return jwt.encode(
        payload,
        settings.JWT_SECRET.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )


async def set_password(session: AsyncSession, data: PortalSetPassword) -> None:
    """First-time setup. One generic error covers an unknown phone, a
    wrong NID and a not-yet-approved member, so the endpoint cannot be
    used to probe which phone numbers belong to members."""
    member = await member_repositories.get_member_by_phone(session, data.phone)
    if (
        member is None
        or member.nid_last4 != data.nid_last4
        or member.status != MemberStatus.active
        or not member.is_active
    ):
        raise UnauthorizedError(
            "Phone number or NID does not match our records"
        )
    if member.password_hash:
        raise ConflictError(
            "Password already set. Log in, or ask the somiti office for help."
        )
    member.password_hash = hash_password(data.new_password)
    # Changing the password kills every other portal token.
    member.token_version += 1
    await session.flush()


async def login(session: AsyncSession, data: PortalLogin) -> str:
    member = await member_repositories.get_member_by_phone(session, data.phone)
    if (
        member is None
        or not member.password_hash
        or member.status != MemberStatus.active
        or not member.is_active
        or not verify_password(data.password, member.password_hash)
    ):
        raise UnauthorizedError("Phone number or password is incorrect")
    return _member_token(member)


async def change_password(
    session: AsyncSession, member: Member, data: PortalChangePassword
) -> None:
    if not member.password_hash or not verify_password(
        data.old_password, member.password_hash
    ):
        # 400, not 401: the member's token is fine — the portal
        # treats any 401 as a dead session and would log them out
        # instead of showing this message.
        raise ValidationError("Current password is incorrect")
    member.password_hash = hash_password(data.new_password)
    # Changing the password kills every other portal token.
    member.token_version += 1
    await session.flush()


async def my_passbook(session: AsyncSession, member: Member) -> PortalMeOut:
    """The member's own statement, composed from the same services the
    staff pages use — the numbers can never disagree."""
    balance = await member_services.get_balance(session, member.id)
    loans = await loan_services.list_loans(
        session, member_id=member.id, limit=200
    )
    loan_ids = {loan.id for loan in loans}
    due = [
        row
        for row in await installment_services.list_due(
            session, on_date=today_dhaka()
        )
        if row.loan_id in loan_ids
    ]
    area = await area_repositories.get_area_by_id(session, member.area_id)

    groups: list[PortalGroupOut] = []
    winnings: list[PortalWinningOut] = []
    for group in await repositories.list_member_groups(session, member.id):
        status = await gata_services.get_status(session, group.id)
        groups.append(
            PortalGroupOut(
                group_id=group.id,
                name=group.name,
                amount=group.amount,
                frequency=_enum_value(group.frequency),
                status=_enum_value(group.status),
                current_round=status.current_round,
                total_rounds=status.total_rounds,
                paid_this_round=member.id in status.paid_member_ids,
            )
        )
        for row in await gata_services.list_payout_history(session, group.id):
            if row.winner_member_id == member.id:
                winnings.append(
                    PortalWinningOut(
                        group_id=group.id,
                        group_name=group.name,
                        round_number=row.round_number,
                        amount=row.amount,
                        payment_method=(
                            _enum_value(row.payment_method)
                            if row.payment_method is not None
                            else None
                        ),
                        paid_on=row.paid_on,
                    )
                )

    payments = await installment_services.list_member_payments(
        session, member.id
    )
    return PortalMeOut(
        member=MemberOut.model_validate(member),
        area_name=area.name if area is not None else None,
        balance=balance,
        loans=[LoanOut.model_validate(loan) for loan in loans],
        due_installments=[
            InstallmentOut.model_validate(row) for row in due
        ],
        groups=groups,
        winnings=winnings,
        payments=payments,
    )


_AI_SYSTEM_PROMPT = """তুমি Kisti Apa সমিতির একজন সদস্য-বান্ধব AI সহকারী। একজন সদস্য তার নিজের ঋণ, কিস্তি আর সঞ্চয় নিয়ে পরামর্শ চাইছেন।

নিয়ম:
- উত্তরে শুধু নিচে দেওয়া সদস্যের নিজের তথ্য আর সমিতির নিয়ম ব্যবহার করবে। তথ্যে যা নেই, তা বানিয়ে বলবে না — দরকার হলে বলবে এই তথ্য তোমার কাছে নেই, অফিসে যোগাযোগ করতে।
- পরামর্শ হবে ব্যবহারিক আর সহজ: কিস্তি কীভাবে সময়মতো দেওয়া যায়, বকেয়া কীভাবে শোধ করা যায়, সঞ্চয়ে কীভাবে নিয়মিত থাকা যায় — এই ধরনের।
- সদস্য যে ভাষায় প্রশ্ন করেছেন, সেই ভাষায় উত্তর দেবে — বাংলা প্রশ্নে বাংলা, Banglish (Roman) প্রশ্নে Roman, English প্রশ্নে English।
- উত্তর ছোট আর পরিষ্কার রাখবে, দরকার হলে ২-৪টি পয়েন্টে ভাগ করবে। টাকার অঙ্ক ইংরেজি সংখ্যায় লিখবে।
- তুমি কোনো লেনদেন করতে পারো না — টাকা নেওয়া, কিস্তি জমা করা বা পে-আউট তুমি করতে পারো না; সেগুলোর জন্য কালেক্টর বা অফিসের কথা বলবে।"""


async def ai_suggestion(
    session: AsyncSession, member: Member, data: PortalAiAsk
) -> PortalAiReply:
    """One AI answer built from the member's own passbook numbers plus
    the somiti rule book — the member sees advice about his own
    account, never anyone else's."""
    me = await my_passbook(session, member)
    balance = me.balance
    due_total = sum(
        (row.amount_due - row.amount_paid for row in me.due_installments),
        start=balance.remaining.__class__(0),
    )
    lines = [
        f"সদস্যের নাম: {member.full_name}",
        f"এলাকা: {me.area_name or 'জানা নেই'}",
        (
            f"ঋণের হিসাব: মোট ঋণ {balance.loan_total} টাকা, "
            f"মোট জমা {balance.total_paid} টাকা, "
            f"বাকি {balance.remaining} টাকা, "
            f"মোট লেট ফি {balance.late_fee_total} টাকা"
        ),
        f"বকেয়া কিস্তি: {len(me.due_installments)}টি, মোট বকেয়া {due_total} টাকা",
    ]
    for group in me.groups:
        lines.append(
            f"সঞ্চয় গ্রুপ '{group.name}': প্রতি পর্বে {group.amount} টাকা, "
            f"অবস্থা {group.status}, রাউন্ড {group.current_round}/{group.total_rounds}, "
            f"এই রাউন্ডে জমা দিয়েছে: {'হ্যাঁ' if group.paid_this_round else 'না'}"
        )
    for win in me.winnings:
        lines.append(
            f"সঞ্চয়ে জিতেছে: '{win.group_name}' রাউন্ড {win.round_number} — "
            f"{win.amount} টাকা"
        )
    knowledge = await knowledge_services.search_knowledge(
        session, data.question
    )
    rules = [row["content"] for row in knowledge.get("results", [])]
    if rules:
        lines.append("সমিতির নিয়ম থেকে:")
        lines.extend(rules)
    context = "\n".join(lines)
    reply = await generate_reply(
        _AI_SYSTEM_PROMPT,
        [
            ChatMessage(
                role="user",
                content=(
                    f"[সদস্যের তথ্য]\n{context}\n\n"
                    f"[সদস্যের প্রশ্ন]\n{data.question}"
                ),
            )
        ],
    )
    return PortalAiReply(reply=reply)
