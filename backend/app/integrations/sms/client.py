import logging

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

__all__ = ["SmsError", "normalize_bd_phone", "send_sms"]


class SmsError(AppError):
    status_code = 502
    code = "sms_error"
    default_message = "The SMS could not be sent right now."


def normalize_bd_phone(phone: str) -> str:
    """Gateway format is the full international number: 8801XXXXXXXXX."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if digits.startswith("880"):
        return digits
    if digits.startswith("0"):
        return "880" + digits[1:]
    return digits


async def send_sms(phone: str, message: str) -> str:
    """Send one SMS through the configured gateway and return the
    gateway's raw response text. This is the only place in the app
    that talks to the SMS gateway."""
    settings = get_settings()
    params = {
        "api_key": settings.SMS_API_KEY_VALUE,
        "type": "text",
        "number": normalize_bd_phone(phone),
        "senderid": settings.SMS_SENDER_ID,
        "message": message,
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(settings.SMS_API_URL, params=params)
    except Exception:
        logger.exception("SMS gateway request failed")
        raise SmsError() from None
    text = response.text.strip()
    # BulkSMSBD answers JSON with response_code 202 on success; other
    # gateways of the same shape answer 200. Anything else is a failure
    # the caller records — the raw text is kept for the log either way.
    if response.status_code == 200 and ('"response_code":202' in text.replace(" ", "") or "202" in text[:40]):
        return text
    if response.status_code == 200 and "success" in text.lower():
        return text
    logger.warning("SMS gateway refused: %s", text[:200])
    raise SmsError(f"SMS gateway refused: {text[:120]}")
