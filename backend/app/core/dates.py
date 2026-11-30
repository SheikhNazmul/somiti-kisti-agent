"""Date helpers shared by the modules.

Business dates (when a payment was collected, what "today" means for a
collection total) follow the Asia/Dhaka calendar, not the server's —
the production server runs on UTC, and a payment taken in Dhaka early
in the morning must land on the Dhaka day it was collected.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

DHAKA = ZoneInfo("Asia/Dhaka")


def today_dhaka() -> date:
    return datetime.now(DHAKA).date()
