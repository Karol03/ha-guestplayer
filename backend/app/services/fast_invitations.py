from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Self

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.services.invitation_limits import (
    MAX_DEVICES_PER_INVITATION,
    MIN_DEVICES_PER_INVITATION,
    report_invitation_allowance_range,
)
from app.services.invitations import Privilege, create_invitation, invitation_public_url


class FastInvitationSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lifetime_minutes: int = Field(strict=True, ge=1, le=365 * 24 * 60)
    usage_limit: int = Field(strict=True, ge=MIN_DEVICES_PER_INVITATION, le=MAX_DEVICES_PER_INVITATION)
    privileges: list[Privilege] = Field(min_length=1)

    _report_usage_limit = field_validator("usage_limit", mode="wrap")(report_invitation_allowance_range)

    @field_validator("privileges")
    @classmethod
    def normalize_privileges(cls, values: list[Privilege]) -> list[Privilege]:
        return sorted(set(values))


class FastInvitationPreset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = Field(strict=True)
    settings: FastInvitationSettings | None

    @model_validator(mode="after")
    def require_settings_when_enabled(self) -> Self:
        if self.enabled and self.settings is None:
            raise ValueError("configure fast invitation settings before enabling")
        return self


def read_fast_invitation(db: sqlite3.Connection) -> FastInvitationPreset:
    row = db.execute("SELECT fast_invitation FROM configuration WHERE id=1").fetchone()
    if row is not None:
        try:
            return FastInvitationPreset.model_validate_json(row["fast_invitation"])
        except ValidationError:
            pass
    raise HTTPException(503, "fast invitation settings are unavailable")


def create_fast_invitation(db: sqlite3.Connection) -> tuple[dict, str, str]:
    # Take the write lock before reading so a concurrent settings save cannot overtake the trigger.
    db.execute("BEGIN IMMEDIATE")
    preset = read_fast_invitation(db)
    if not preset.enabled or preset.settings is None:
        raise HTTPException(409, "fast invitations are disabled")
    public_url = invitation_public_url()
    current = datetime.now(UTC)
    settings = preset.settings
    invitation, token = create_invitation(
        db, current, current + timedelta(minutes=settings.lifetime_minutes),
        settings.usage_limit, settings.privileges, current, source="dashboard",
    )
    return invitation, token, public_url
