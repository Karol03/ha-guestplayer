"""Strict parsing of the add-on's administrator-only option."""

import logging
from collections.abc import Mapping

logger = logging.getLogger(__name__)


def admin_only_option(options: Mapping[str, object]) -> bool:
    value = options.get("admin_only", True)
    if isinstance(value, bool):
        return value
    logger.warning("invalid admin_only option; keeping GuestPlayer restricted to administrators")
    return True
