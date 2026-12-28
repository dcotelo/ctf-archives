"""The Captive login check, shared by the portal and the Back Office web."""
from __future__ import annotations

import hmac

from hub.config import Config


def check_login(cfg: Config, user: object, pin: object) -> bool:
    """User is trimmed and case-insensitive; PIN is exact. Both compared in constant time."""
    if not isinstance(user, str) or not isinstance(pin, str):
        return False
    user_ok = hmac.compare_digest(user.strip().casefold().encode(), cfg.captive_user.casefold().encode())
    pin_ok = hmac.compare_digest(pin.encode(), cfg.captive_pin.encode())
    return user_ok and pin_ok
