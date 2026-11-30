from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.areas.models import Area
from app.modules.collections import repositories
from app.modules.users.models import User, UserRole


def _week_bounds(today: date) -> tuple[date, date]:
    monday = today - timedelta(days=today.weekday())
    return monday, monday + timedelta(days=6)


async def _area_names(session: AsyncSession) -> dict[int, str]:
    areas = await session.scalars(select(Area))
    return {area.id: area.name for area in areas}


async def my_summary(session: AsyncSession, user: User) -> dict:
    monday, sunday = _week_bounds(date.today())
    collected_week = await repositories.collected_by_user_between(
        session, user.id, monday, sunday
    )
    collected_total = await repositories.collected_by_user_total(
        session, user.id
    )
    due = Decimal("0")
    if user.area_id is not None:
        due = await repositories.due_in_area_between(
            session, user.area_id, monday, sunday
        )
    return {
        "week_start": monday,
        "week_end": sunday,
        "area_id": user.area_id,
        "collected_this_week": collected_week,
        "collected_total": collected_total,
        "due_this_week": due,
    }


async def area_summary(session: AsyncSession, actor: User) -> dict:
    monday, sunday = _week_bounds(date.today())
    names = await _area_names(session)
    if actor.role == UserRole.manager:
        collectors = await repositories.list_active_collectors(
            session, area_id=actor.area_id
        )
        managers = [
            manager
            for manager in await repositories.list_active_managers(session)
            if manager.area_id != actor.area_id
        ]
    else:
        collectors = await repositories.list_active_collectors(session)
        managers = await repositories.list_active_managers(session)
    collector_rows = []
    for collector in collectors:
        collector_rows.append(
            {
                "user_id": collector.id,
                "full_name": collector.full_name,
                "email": collector.email,
                "area_id": collector.area_id,
                "area_name": names.get(collector.area_id),
                "collected_this_week": (
                    await repositories.collected_by_user_between(
                        session, collector.id, monday, sunday
                    )
                ),
            }
        )
    manager_rows = []
    for manager in managers:
        total = Decimal("0")
        if manager.area_id is not None:
            total = await repositories.collected_in_area_between(
                session, manager.area_id, monday, sunday
            )
        manager_rows.append(
            {
                "user_id": manager.id,
                "full_name": manager.full_name,
                "area_id": manager.area_id,
                "area_name": names.get(manager.area_id),
                "collected_this_week": total,
            }
        )
    return {
        "week_start": monday,
        "week_end": sunday,
        "collectors": collector_rows,
        "other_managers": manager_rows,
    }
