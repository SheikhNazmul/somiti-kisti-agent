from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today_dhaka
from app.modules.areas.models import Area
from app.modules.collections import repositories
from app.modules.users.models import User, UserRole


def _week_bounds(today: date) -> tuple[date, date]:
    monday = today - timedelta(days=today.weekday())
    return monday, monday + timedelta(days=6)


async def _area_names(session: AsyncSession) -> dict[int, str]:
    areas = await session.scalars(select(Area))
    return {area.id: area.name for area in areas}


def _user_area_ids(user: User) -> list[int]:
    """All areas a user covers (falling back to the primary column)."""
    ids = [area.id for area in user.areas]
    if not ids and user.area_id is not None:
        ids = [user.area_id]
    return ids


async def my_summary(session: AsyncSession, user: User) -> dict:
    today = today_dhaka()
    monday, sunday = _week_bounds(today)
    collected_today = await repositories.collected_by_user_between(
        session, user.id, today, today
    )
    collected_week = await repositories.collected_by_user_between(
        session, user.id, monday, sunday
    )
    collected_total = await repositories.collected_by_user_total(
        session, user.id
    )
    due = Decimal("0")
    for area_id in _user_area_ids(user):
        due += await repositories.due_in_area_between(
            session, area_id, monday, sunday
        )
    return {
        "today": today,
        "week_start": monday,
        "week_end": sunday,
        "area_id": user.area_id,
        "collected_today": collected_today,
        "collected_this_week": collected_week,
        "collected_total": collected_total,
        "due_this_week": due,
    }


async def area_summary(session: AsyncSession, actor: User) -> dict:
    today = today_dhaka()
    monday, sunday = _week_bounds(today)
    names = await _area_names(session)
    if actor.role == UserRole.manager:
        actor_area_ids = _user_area_ids(actor)
        collectors = await repositories.list_active_collectors(
            session, area_ids=actor_area_ids or None
        )
        # Manager-level totals are admin-only information: a manager
        # never receives other managers' figures, not even their own
        # row as a comparison — only his own area's collectors.
        managers = []
    else:
        collectors = await repositories.list_active_collectors(session)
        managers = await repositories.list_active_managers(session)
    collector_rows = []
    for collector in collectors:
        collector_area_ids = _user_area_ids(collector)
        collector_rows.append(
            {
                "user_id": collector.id,
                "full_name": collector.full_name,
                "email": collector.email,
                "area_id": collector.area_id,
                "area_name": names.get(collector.area_id),
                "area_names": [
                    names[a] for a in collector_area_ids if a in names
                ],
                "collected_today": (
                    await repositories.collected_by_user_between(
                        session, collector.id, today, today
                    )
                ),
                "collected_this_week": (
                    await repositories.collected_by_user_between(
                        session, collector.id, monday, sunday
                    )
                ),
                "collected_total": (
                    await repositories.collected_by_user_total(
                        session, collector.id
                    )
                ),
            }
        )
    manager_rows = []
    for manager in managers:
        today_total = Decimal("0")
        week_total = Decimal("0")
        all_total = Decimal("0")
        manager_area_ids = _user_area_ids(manager)
        for area_id in manager_area_ids:
            today_total += await repositories.collected_in_area_between(
                session, area_id, today, today
            )
            week_total += await repositories.collected_in_area_between(
                session, area_id, monday, sunday
            )
            all_total += await repositories.collected_in_area_total(
                session, area_id
            )
        manager_rows.append(
            {
                "user_id": manager.id,
                "full_name": manager.full_name,
                "area_id": manager.area_id,
                "area_name": names.get(manager.area_id),
                "area_names": [
                    names[a] for a in manager_area_ids if a in names
                ],
                "collected_today": today_total,
                "collected_this_week": week_total,
                "collected_total": all_total,
            }
        )
    if actor.role == UserRole.manager and actor_area_ids:
        grand_today = Decimal("0")
        grand_total = Decimal("0")
        for area_id in actor_area_ids:
            grand_today += await repositories.collected_in_area_between(
                session, area_id, today, today
            )
            grand_total += await repositories.collected_in_area_total(
                session, area_id
            )
    else:
        grand_today = await repositories.collected_all_between(
            session, today, today
        )
        grand_total = await repositories.collected_all_total(session)
    return {
        "today": today,
        "week_start": monday,
        "week_end": sunday,
        "grand_today": grand_today,
        "grand_total": grand_total,
        "collectors": collector_rows,
        "other_managers": manager_rows,
    }
