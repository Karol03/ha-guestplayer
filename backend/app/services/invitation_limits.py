import secrets
from collections import Counter

from pydantic import ValidationError, ValidatorFunctionWrapHandler
from pydantic_core import PydanticCustomError

MIN_DEVICES_PER_INVITATION = 1
MAX_DEVICES_PER_INVITATION = 32
MAX_INVITATION_GROUPS = 16
MARKER_COLOR_COUNT = 16
MARKER_SIGN_COUNT = 32
MARKER_CAPACITY = MARKER_COLOR_COUNT * MARKER_SIGN_COUNT


def report_invitation_allowance_range(value: object, handler: ValidatorFunctionWrapHandler) -> int:
    try:
        return handler(value)
    except ValidationError as exc:
        if exc.errors()[0]["type"] not in {"greater_than_equal", "less_than_equal"}:
            raise
        raise PydanticCustomError(
            "invitation_allowance_range",
            "Usage limit must be between {minimum} and {maximum}.",
            {"minimum": MIN_DEVICES_PER_INVITATION, "maximum": MAX_DEVICES_PER_INVITATION},
        ) from exc


def available_marker_slot(db) -> int | None:
    """Pick a random free slot among those whose color, then sign, is least used by retained tokens."""
    slots = {row[0] for row in db.execute("SELECT marker_slot FROM devices WHERE marker_slot IS NOT NULL")}
    free = [slot for slot in range(MARKER_CAPACITY) if slot not in slots]
    if not free:
        return None
    colors = Counter(slot // MARKER_SIGN_COUNT for slot in slots)
    signs = Counter(slot % MARKER_SIGN_COUNT for slot in slots)

    def usage(slot: int) -> tuple[int, int]:
        return colors[slot // MARKER_SIGN_COUNT], signs[slot % MARKER_SIGN_COUNT]

    least_used = min(map(usage, free))
    return secrets.choice([slot for slot in free if usage(slot) == least_used])


def marker_coordinates(slot: int | None) -> dict[str, int] | None:
    if slot is None:
        return None
    color_id, mark_id = divmod(slot, MARKER_SIGN_COUNT)
    return {"color_id": color_id, "mark_id": mark_id}
