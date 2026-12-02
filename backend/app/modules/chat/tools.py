from datetime import date, timedelta
from typing import Any

from google.genai import types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today_dhaka
from app.core.errors import AppError
from app.modules.areas import repositories as area_repositories
from app.modules.gata import repositories as gata_repositories
from app.modules.gata import services as gata_services
from app.modules.installments import repositories as installment_repositories
from app.modules.installments import services as installment_services
from app.modules.knowledge import services as knowledge_services
from app.modules.loans import repositories as loan_repositories
from app.modules.members import repositories as member_repositories
from app.modules.members import services as member_services
from app.modules.users import repositories as user_repositories
from app.modules.users.models import User, UserRole, user_areas

# Read-only tools the chat assistant may call to answer with real data.
# The model never touches the database itself: it asks for a tool by name,
# execute_tool runs the matching service and returns plain data.
TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="find_member",
        description=(
            "Find somiti members by name or phone number. Use this first "
            "when a question mentions a member by name, to get the member id. "
            "Each result also includes the member's area name and the "
            "collectors responsible for that area."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "search": types.Schema(
                    type=types.Type.STRING,
                    description="Part of the member's name, or a phone number.",
                )
            },
            required=["search"],
        ),
    ),
    types.FunctionDeclaration(
        name="get_member_balance",
        description=(
            "Get one member's loan totals: total payable, total paid and "
            "remaining balance. Needs the member id from find_member."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "member_id": types.Schema(type=types.Type.INTEGER)
            },
            required=["member_id"],
        ),
    ),
    types.FunctionDeclaration(
        name="list_due_installments",
        description=(
            "List installments that are due and not fully paid, optionally "
            "for one area. Returns the total count and the first few items. "
            "Each item includes the member's area and the collectors "
            "responsible for that area, so a defaulter can be named "
            "together with their collector."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "area_id": types.Schema(type=types.Type.INTEGER)
            },
        ),
    ),
    types.FunctionDeclaration(
        name="list_gata_groups",
        description="List all gata groups with their status.",
        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
    ),
    types.FunctionDeclaration(
        name="get_gata_status",
        description=(
            "Get one gata group's status: current round, how many winners "
            "so far, and which members have not paid in the current round."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "group_id": types.Schema(type=types.Type.INTEGER)
            },
            required=["group_id"],
        ),
    ),
    types.FunctionDeclaration(
        name="search_knowledge",
        description=(
            "Search the somiti's rule book for how things work: loan and "
            "installment rules, gata rules, membership rules. Use this for "
            "questions about rules and procedures, not for one member's "
            "personal numbers."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "query": types.Schema(
                    type=types.Type.STRING,
                    description="The rule question, in the user's own words.",
                )
            },
            required=["query"],
        ),
    ),
    types.FunctionDeclaration(
        name="get_collection_summary",
        description=(
            "Get the total money collected in a period: loan installments "
            "paid plus gata (Islamic rotating savings) payments, each part "
            "and the grand total. Use this for questions like 'how much "
            "was collected this week / today / this month in total'. "
            "period is one of: today, last_7_days, this_month, custom. "
            "For custom, also pass start_date and end_date as YYYY-MM-DD."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "period": types.Schema(
                    type=types.Type.STRING,
                    description=(
                        "today, last_7_days, this_month or custom."
                    ),
                ),
                "start_date": types.Schema(
                    type=types.Type.STRING,
                    description="First day (YYYY-MM-DD), only for custom.",
                ),
                "end_date": types.Schema(
                    type=types.Type.STRING,
                    description="Last day (YYYY-MM-DD), only for custom.",
                ),
            },
        ),
    ),
]


async def _area_context(session: AsyncSession, area_id: int) -> dict:
    """Area name plus the active collectors who cover the area.

    Members are not tied to one collector directly — collectors cover
    areas — so "whose member is this" is answered through the area.
    """
    area = await area_repositories.get_area_by_id(session, area_id)
    rows = await session.scalars(
        select(User)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(
            user_areas.c.area_id == area_id,
            User.role == UserRole.collector,
            User.is_active.is_(True),
        )
    )
    collectors = []
    for collector in rows.all():
        supervisor = None
        if collector.manager_id is not None:
            manager = await user_repositories.get_user_by_id(
                session, collector.manager_id
            )
            supervisor = manager.full_name if manager else None
        collectors.append(
            {"name": collector.full_name, "supervisor": supervisor}
        )
    return {
        "area_name": area.name if area else None,
        "collectors": collectors,
    }


async def _find_member(
    session: AsyncSession, args: dict[str, Any], viewer=None
) -> dict:
    members = await member_services.list_members(
        session, search=str(args["search"]), limit=5, viewer=viewer
    )
    results = []
    for member in members:
        context = await _area_context(session, member.area_id)
        results.append(
            {
                "id": member.id,
                "full_name": member.full_name,
                "name_bn": member.name_bn,
                "phone": member.phone,
                "area_id": member.area_id,
                "area_name": context["area_name"],
                "collectors": context["collectors"],
                "account_type": member.account_type.value,
            }
        )
    return {"members": results}


async def _get_member_balance(
    session: AsyncSession, args: dict[str, Any], viewer=None
) -> dict:
    balance = await member_services.get_balance(
        session, int(args["member_id"]), viewer=viewer
    )
    result = {
        "member_id": balance.member_id,
        "loan_total": str(balance.loan_total),
        "total_paid": str(balance.total_paid),
        "remaining": str(balance.remaining),
    }
    try:
        member = await member_services.get_member(session, balance.member_id)
        context = await _area_context(session, member.area_id)
        result["member_name"] = member.full_name
        result["area_name"] = context["area_name"]
        result["collectors"] = context["collectors"]
    except AppError:
        pass
    return result


async def _list_due_installments(
    session: AsyncSession, args: dict[str, Any], viewer=None
) -> dict:
    area_id = args.get("area_id")
    due = await installment_services.list_due(
        session,
        area_id=int(area_id) if area_id is not None else None,
        viewer=viewer,
    )
    top = due[:10]
    loans = await loan_repositories.get_loans_by_ids(
        session, [row.loan_id for row in top]
    )
    members_by_id = await member_repositories.get_members_by_ids(
        session,
        [loan.member_id for loan in loans.values() if loan is not None],
    )
    items = []
    context_cache: dict[int, dict] = {}
    for installment in top:
        loan = loans.get(installment.loan_id)
        member = None
        if loan is not None:
            member = members_by_id.get(loan.member_id)
        context = {"area_name": None, "collectors": []}
        if member is not None:
            if member.area_id not in context_cache:
                context_cache[member.area_id] = await _area_context(
                    session, member.area_id
                )
            context = context_cache[member.area_id]
        items.append(
            {
                "member_name": member.full_name if member else None,
                "area_name": context["area_name"],
                "collectors": context["collectors"],
                "loan_id": installment.loan_id,
                "due_date": installment.due_date.isoformat(),
                "amount_due": str(installment.amount_due),
                "amount_paid": str(installment.amount_paid),
            }
        )
    return {"total_due": len(due), "items": items}


async def _list_gata_groups(
    session: AsyncSession, args: dict[str, Any], viewer=None
) -> dict:
    groups = await gata_services.list_groups(session)
    return {
        "groups": [
            {
                "id": group.id,
                "name": group.name,
                "amount": str(group.amount),
                "frequency": group.frequency.value,
                "total_slots": group.total_slots,
                "status": group.status.value,
            }
            for group in groups
        ]
    }


async def _get_gata_status(
    session: AsyncSession, args: dict[str, Any], viewer=None
) -> dict:
    status = await gata_services.get_status(session, int(args["group_id"]))
    return {
        "group_id": status.group_id,
        "status": status.status.value,
        "current_round": status.current_round,
        "total_rounds": status.total_rounds,
        "winners_count": status.winners_count,
        "unpaid_member_names": status.unpaid_member_names,
    }


async def _search_knowledge(
    session: AsyncSession, args: dict[str, Any]
) -> dict:
    result = await knowledge_services.search_knowledge(
        session, str(args["query"])
    )
    return {"passages": [row["content"] for row in result["results"]]}


async def _get_collection_summary(
    session: AsyncSession, args: dict[str, Any], viewer=None
) -> dict:
    today = today_dhaka()
    period = str(args.get("period") or "last_7_days")
    if period == "today":
        start = end = today
    elif period == "this_month":
        start = today.replace(day=1)
        end = today
    elif period == "custom":
        try:
            start = date.fromisoformat(str(args["start_date"]))
            end = date.fromisoformat(str(args["end_date"]))
        except (KeyError, ValueError):
            return {
                "error": (
                    "A custom period needs start_date and end_date "
                    "as YYYY-MM-DD."
                )
            }
        if end < start:
            start, end = end, start
    else:
        # last_7_days, and the fallback for anything unrecognised.
        start = today - timedelta(days=6)
        end = today
    if viewer is not None and viewer.role != UserRole.admin:
        # Staff below admin see only the money they collected
        # themselves, never the whole somiti's totals.
        installment_total, installment_count = (
            await installment_repositories.sum_collected_by_user_between(
                session, viewer.id, start, end
            )
        )
        gata_total, gata_count = (
            await gata_repositories.sum_collected_by_user_between(
                session, viewer.id, start, end
            )
        )
    else:
        installment_total, installment_count = (
            await installment_repositories.sum_collected_between(
                session, start, end
            )
        )
        gata_total, gata_count = (
            await gata_repositories.sum_collected_between(session, start, end)
        )
    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "installment_collected": str(installment_total),
        "installment_payments": installment_count,
        "gata_collected": str(gata_total),
        "gata_payments": gata_count,
        "total_collected": str(installment_total + gata_total),
    }


_HANDLERS = {
    "find_member": _find_member,
    "get_member_balance": _get_member_balance,
    "list_due_installments": _list_due_installments,
    "list_gata_groups": _list_gata_groups,
    "get_gata_status": _get_gata_status,
    "search_knowledge": _search_knowledge,
    "get_collection_summary": _get_collection_summary,
}


async def execute_tool(
    session: AsyncSession,
    name: str,
    args: dict[str, Any],
    viewer=None,
) -> dict:
    """Run one tool call and return plain data for the model.

    Expected failures (for example an unknown member id) come back as an
    error dict so the model can explain them instead of crashing the chat.
    """
    handler = _HANDLERS.get(name)
    if handler is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return await handler(session, args, viewer)
    except AppError as error:
        return {"error": error.message}
