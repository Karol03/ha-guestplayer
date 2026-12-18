from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DelayMinutes = Annotated[int, Field(ge=1, le=365 * 24 * 60)]


class AutoCleaningUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool | None = None
    delay_minutes: DelayMinutes | None = None
    dashboard_delay_minutes: DelayMinutes | None = None

    @model_validator(mode="after")
    def require_supplied_values(self) -> Self:
        supplied = self.model_fields_set
        if not supplied or ("enabled" in supplied and self.enabled is None):
            raise ValueError("supply valid auto-cleaning settings")
        if "dashboard_delay_minutes" in supplied and self.dashboard_delay_minutes is None:
            raise ValueError("supply a dashboard invitation delay")
        if (
            "delay_minutes" in supplied
            and self.delay_minutes is None
            and not (self.is_legacy_full_save and self.enabled is False)
        ):
            raise ValueError("supply an add-on invitation delay")
        return self

    @property
    def is_legacy_full_save(self) -> bool:
        return self.model_fields_set == {"enabled", "delay_minutes"}


class AutoCleaningSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool
    delay_minutes: DelayMinutes | None
    dashboard_delay_minutes: DelayMinutes | None

    @model_validator(mode="after")
    def require_delays_when_enabled(self) -> Self:
        if self.enabled and (self.delay_minutes is None or self.dashboard_delay_minutes is None):
            raise ValueError("configure both auto-cleaning delays before enabling")
        return self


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
    # Merge against the persisted preference under the same lock used by cleanup.
    db.execute("BEGIN IMMEDIATE")
    previous = read_auto_cleaning(db)
    settings = AutoCleaningSettings.model_validate(previous.model_dump() | update.model_dump(exclude_unset=True))
    db.execute("UPDATE configuration SET auto_cleaning=? WHERE id=1", (settings.model_dump_json(),))
    return settings


def clean_empty_invitations(db: sqlite3.Connection, current: datetime) -> None:
    # Serialize both the preference read and eligibility check with saves and guest joins.
    db.execute("BEGIN IMMEDIATE")
    settings = read_auto_cleaning(db)
    if not settings.enabled or settings.delay_minutes is None or settings.dashboard_delay_minutes is None:
        return
    current = current.astimezone(UTC)
    addon_cutoff = current - timedelta(minutes=settings.delay_minutes)
    dashboard_cutoff = current - timedelta(minutes=settings.dashboard_delay_minutes)
    db.execute(
        "DELETE FROM invitations WHERE "
        "((source='addon' AND created_at <= ?) OR (source='dashboard' AND created_at <= ?)) "
        "AND NOT EXISTS (SELECT 1 FROM devices WHERE invitation_id=invitations.id)",
        (addon_cutoff.isoformat(), dashboard_cutoff.isoformat()),
    )
