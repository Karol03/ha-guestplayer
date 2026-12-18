from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DelayMinutes = Annotated[int, Field(ge=1, le=365 * 24 * 60)]


class AutoCleaningToggle(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool


class AutoCleaningDelay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    delay_minutes: DelayMinutes


class AutoCleaningSettings(AutoCleaningToggle):
    delay_minutes: DelayMinutes | None

    @model_validator(mode="after")
    def require_delay_when_enabled(self) -> Self:
        if self.enabled and self.delay_minutes is None:
            raise ValueError("configure an auto-cleaning delay before enabling")
        return self


AutoCleaningUpdate = AutoCleaningSettings | AutoCleaningToggle | AutoCleaningDelay


class AutoCleaningSettingsUnavailable(RuntimeError):
    pass


def read_auto_cleaning(db: sqlite3.Connection) -> AutoCleaningSettings:
    row = db.execute("SELECT auto_cleaning FROM configuration WHERE id=1").fetchone()
    if row is not None:
        try:
            return AutoCleaningSettings.model_validate_json(row["auto_cleaning"])
        except ValidationError:
            pass
    raise AutoCleaningSettingsUnavailable("auto-cleaning settings are unavailable")


def save_auto_cleaning(db: sqlite3.Connection, update: AutoCleaningUpdate) -> AutoCleaningSettings:
    if isinstance(update, AutoCleaningSettings):
        settings = update
    else:
        # Merge against the persisted preference under the same lock used by cleanup.
        db.execute("BEGIN IMMEDIATE")
        previous = read_auto_cleaning(db)
        settings = AutoCleaningSettings.model_validate(previous.model_dump() | update.model_dump())
    db.execute("UPDATE configuration SET auto_cleaning=? WHERE id=1", (settings.model_dump_json(),))
    return settings


def clean_empty_invitations(db: sqlite3.Connection, current: datetime) -> None:
    # Serialize both the preference read and eligibility check with saves and guest joins.
    db.execute("BEGIN IMMEDIATE")
    settings = read_auto_cleaning(db)
    if not settings.enabled or settings.delay_minutes is None:
        return
    cutoff = current.astimezone(UTC) - timedelta(minutes=settings.delay_minutes)
    db.execute(
        "DELETE FROM invitations WHERE created_at <= ? "
        "AND NOT EXISTS (SELECT 1 FROM devices WHERE invitation_id=invitations.id)",
        (cutoff.isoformat(),),
    )
