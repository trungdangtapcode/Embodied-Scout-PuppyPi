"""Versioned, robot-scoped operator preferences. No credentials or actuator state."""

from __future__ import annotations

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from teach_and_find.config import exploration_defaults
from teach_and_find.errors import AssistantError


class _Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, allow_inf_nan=False
    )


class MissionLimits(_Record):
    max_duration_s: int = Field(ge=1, le=86400)
    target_coverage: float = Field(ge=0.01, le=1, multiple_of=0.01)
    max_frontiers: int = Field(ge=1, le=1000)
    max_no_progress_s: int = Field(ge=1, le=3600)
    return_to_origin: bool


class VLASettings(_Record):
    model: Literal["lightnav-0.5", "minicpm-robottrack"]
    max_loops: int = Field(ge=1, le=100000)
    max_loops_per_target: int = Field(ge=1, le=100000)
    inference_hz: float = Field(ge=0.1, le=10, multiple_of=0.1)
    preserve_history: bool
    max_retries: int = Field(ge=0, le=10)


class MappingSettings(_Record):
    backend: Literal["artdeco"]
    stream_hz: float = Field(ge=0.01, le=120, multiple_of=0.01)
    auto_save_interval_s: int = Field(ge=1, le=86400)


class TeamSettings(_Record):
    enabled: bool
    max_agents: int = Field(ge=2, le=16)
    shared_map: bool


class ExplorationProfile(_Record):
    exploration: MissionLimits
    vla: VLASettings
    mapping: MappingSettings
    multi_agent: TeamSettings


class ProfileRevision(_Record):
    schema_version: int = Field(ge=1, le=1)
    revision: int = Field(ge=0, le=2**53 - 1)
    settings: ExplorationProfile


def numeric_limits() -> dict:
    """Expose the same ranges and increments to native number controls."""
    limits = {}
    for group in (MissionLimits, VLASettings, MappingSettings, TeamSettings):
        for key, field in group.model_json_schema()["properties"].items():
            if "minimum" in field:
                limits[key] = {
                    "min": field["minimum"],
                    "max": field["maximum"],
                    "step": field.get("multipleOf", 1),
                }
    return limits


class ProfileStore:
    """One current revision. A write must match the operator's last read."""

    def __init__(self, directory: str | Path, stream_hz: float = 4.0):
        self.path = Path(directory) / "exploration.sqlite3"
        self.stream_hz = stream_hz

    @property
    def defaults(self) -> ExplorationProfile:
        try:
            return ExplorationProfile.model_validate(
                exploration_defaults(self.stream_hz)
            )
        except ValidationError as error:
            raise AssistantError(
                "EXPLORATION_DEFAULTS",
                "Check PUPPYPI_WORLD_MODEL_STREAM_HZ against the supported range and increment.",
            ) from error

    @contextmanager
    def _transaction(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                # The first read also creates the schema. Serialize it with all writers.
                db.execute("BEGIN IMMEDIATE")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    db.execute(
                        "CREATE TABLE profile (id INTEGER PRIMARY KEY CHECK (id=1), body TEXT NOT NULL)"
                    )
                    db.execute("PRAGMA user_version=1")
                elif version != 1:
                    raise AssistantError(
                        "EXPLORATION_VERSION", "Unknown settings database version."
                    )
                row = db.execute("SELECT body FROM profile WHERE id=1").fetchone()
                current = (
                    ProfileRevision.model_validate_json(row[0])
                    if row
                    else ProfileRevision(
                        schema_version=1, revision=0, settings=self.defaults
                    )
                )
                yield db, current
        except (OSError, sqlite3.Error, ValidationError) as error:
            raise AssistantError(
                "EXPLORATION_STORAGE",
                "Cannot read or save exploration settings. Check host storage.",
            ) from error

    def read(self) -> ProfileRevision:
        with self._transaction() as (_, current):
            return current

    def save(self, draft: ProfileRevision) -> ProfileRevision:
        # Validate the reset target before committing, even if a stored row exists.
        _ = self.defaults
        with self._transaction() as (db, current):
            if current.revision != draft.revision:
                raise AssistantError(
                    "EXPLORATION_CONFLICT", "Another operator saved newer settings."
                )
            saved = ProfileRevision(
                schema_version=1, revision=current.revision + 1, settings=draft.settings
            )
            db.execute(
                "INSERT OR REPLACE INTO profile VALUES (1, ?)",
                (saved.model_dump_json(),),
            )
            return saved
