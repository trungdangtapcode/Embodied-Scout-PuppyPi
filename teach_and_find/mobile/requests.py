"""Validated request bodies for the operator HTTP and WebSocket interfaces."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class FrameRequest(StrictModel):
    frame_id: str = Field(min_length=1, max_length=150)


class RenameRequest(StrictModel):
    name: str = Field(min_length=1, max_length=120)


class ChecklistItem(StrictModel):
    object_id: str
    station: str = Field(min_length=1, max_length=120)


class ChecklistRequest(RenameRequest):
    items: list[ChecklistItem] = Field(min_length=1, max_length=50)


class ObservationRequest(FrameRequest):
    object_id: str
    station: str = Field(min_length=1, max_length=120)
    assertion: str
    visibility: float = Field(default=1.0, ge=0, le=1)


class ArmRequest(StrictModel):
    type: str
    challenge: str = Field(max_length=100)
    frame_id: str = Field(max_length=150)


class SceneConfirmation(StrictModel):
    proposal_index: int = Field(ge=0, strict=True)
    object_id: str
    station: str = Field(min_length=1, max_length=120)


class RoomQuery(StrictModel):
    kind: Literal["last_seen", "seen_during", "stayed_at"]
    object_id: str
    station: str | None = None
    start_at: str | None = None
    end_at: str | None = None


class DriveRequest(ArmRequest):
    epoch: str = Field(max_length=100)
    sequence: int = Field(ge=0, strict=True)
    forward: float = Field(ge=-1, le=1)
    turn: float = Field(ge=-1, le=1)
    intent_id: str | None = Field(default=None, min_length=1, max_length=80, pattern=r"^[A-Za-z0-9:_-]+$")


class DriveReleaseRequest(StrictModel):
    type: Literal["release"]
    epoch: str = Field(max_length=100)
    sequence: int = Field(ge=0, strict=True)
    intent_id: str | None = Field(default=None, min_length=1, max_length=80, pattern=r"^[A-Za-z0-9:_-]+$")


class ControlObservation(StrictModel):
    client_id: str = Field(min_length=1, max_length=80)
    connection_id: str = Field(min_length=1, max_length=80)
    intent_id: str | None = Field(default=None, max_length=80)
    command_session_id: str | None = Field(default=None, max_length=80)
    user_agent: str = Field(max_length=512)
    elapsed_ms: float = Field(ge=0, le=1e9)
    display_fps: float = Field(ge=0, le=1000)
    painted_frame_id: str | None = Field(default=None, max_length=150)
    input_to_send_ms: float | None = Field(default=None, ge=0, le=1e7)
    input_to_host_reply_ms: float | None = Field(default=None, ge=0, le=1e7)
    input_to_adapter_reply_ms: float | None = Field(default=None, ge=0, le=1e7)
    input_to_new_paint_ms: float | None = Field(default=None, ge=0, le=1e7)
    arm_reply_ms: float | None = Field(default=None, ge=0, le=1e7)
    status_gap_ms: float = Field(ge=0, le=1e7)
    camera_in_flight: int = Field(ge=0, le=2, strict=True)
    camera_pending: int = Field(ge=0, le=1, strict=True)
    camera_replacements: int = Field(ge=0, strict=True)
    error_code: str | None = Field(default=None, max_length=100)
    image_transfer_ms: float | None = Field(default=None, ge=0, le=1e7)
    image_age_bound_ms: float | None = Field(default=None, ge=0, le=1e7)
    input_to_motion_reply_ms: float | None = Field(default=None, ge=0, le=1e7)
    input_to_motion_frame_ms: float | None = Field(default=None, ge=0, le=1e7)


class MemoryViewRequest(StrictModel):
    region_name: str = Field(min_length=1, max_length=120)
    viewpoint_name: str = Field(min_length=1, max_length=120)


class MemoryEpisodeRequest(StrictModel):
    name: str = Field(min_length=1, max_length=120)


class MemoryCaptureRequest(FrameRequest):
    snapshot_id: str | None = Field(default=None, min_length=1, max_length=100)
    episode_id: str = Field(min_length=1, max_length=100)
    view_id: str = Field(min_length=1, max_length=100)
    request_key: str = Field(min_length=1, max_length=120)


class MemoryQuestionRequest(StrictModel):
    question: str = Field(min_length=1, max_length=2000)
    episode_ids: list[str] = Field(min_length=1, max_length=24)
    request_key: str = Field(min_length=1, max_length=120)
    scope: Literal["recorded_memory"] = "recorded_memory"


class VisionRequest(FrameRequest):
    object_ids: list[str] = Field(min_length=1, max_length=8)
    request_key: str = Field(min_length=1, max_length=120)


class TrackingAnchorRequest(FrameRequest):
    request_key: str = Field(min_length=1, max_length=120)


class TrackingPromptRequest(StrictModel):
    revision: int = Field(ge=0, strict=True)
    points: list[tuple[float, float]] = Field(default_factory=list, max_length=32)
    labels: list[Literal[0, 1]] = Field(default_factory=list, max_length=32)
    box: tuple[float, float, float, float] | None = None


class TrackingStartRequest(StrictModel):
    revision: int = Field(ge=0, strict=True)
    candidate: int = Field(ge=0, le=2, strict=True)


class SearchRequest(StrictModel):
    object_id: str = Field(min_length=1, max_length=128)
    request_key: str = Field(min_length=1, max_length=128)
