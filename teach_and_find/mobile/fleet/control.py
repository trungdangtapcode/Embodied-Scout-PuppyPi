"""Serialize each operator's selected robot and explicit motion handoff."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import RLock

from teach_and_find.mobile.runtime import MotionGrant, OperatorRuntime
from teach_and_find.mobile.sessions import Sessions
from teach_and_find.storage import AssistantError


@dataclass
class Selection:
    robot_id: str | None = None
    generation: int = 0
    last_motion: tuple[str, MotionGrant] | None = None
    changing: bool = False
    blocked: bool = False
    lock: RLock = field(default_factory=RLock)


class FleetControl:
    def __init__(self, sessions: Sessions, robots: dict[str, OperatorRuntime], stop_deadline_s: float):
        self.sessions = sessions
        self.robots = robots
        self.stop_deadline_s = stop_deadline_s
        self.selections: dict[str, Selection] = {}
        self.lock = RLock()

    def selection(self, session: str) -> Selection | None:
        with self.lock:
            state = self.selections.get(session)
            if state is None and self.sessions.valid(session):
                state = self.selections[session] = Selection()
            return state

    def prune_inactive_selections(self) -> int:
        with self.lock:
            stale = self.selections.keys() - self.sessions.active_ids()
            for session in stale:
                del self.selections[session]
            return len(stale)

    def view(self, session: str) -> dict:
        state = self.selection(session)
        if state is None:
            raise AssistantError("FLEET_SESSION_EXPIRED", "Pair again to select a robot.")
        with state.lock:
            return {"selected": state.robot_id, "generation": state.generation,
                    "blocked": state.blocked, "pending": state.changing}

    def select(self, session: str, robot_id: str, generation: int) -> dict:
        state = self.selection(session)
        if state is None:
            raise AssistantError("FLEET_SESSION_EXPIRED", "Pair again to select a robot.")
        with state.lock:
            if not self.sessions.valid(session):
                raise AssistantError("FLEET_SESSION_EXPIRED", "Pair again to select a robot.")
            if state.changing:
                raise AssistantError("FLEET_HANDOFF_BUSY", "Wait for the current robot switch.")
            if state.generation != generation:
                raise AssistantError("FLEET_SELECTION_CHANGED", "The selected robot changed. Choose a target again.")
            if state.robot_id == robot_id and not state.blocked:
                return {"selected": robot_id, "blocked": False, "stop": None}
            state.generation += 1
            state.robot_id = robot_id
            state.changing = True
            last_motion = state.last_motion
        receipt = None
        verified = last_motion is None
        try:
            if last_motion is not None:
                prior_id, grant = last_motion
                prior = self.robots[prior_id]
                with prior.lock:
                    latest = prior.last_motion_grant is grant
                    maintenance = prior.maintenance_hold is not None and prior.maintenance_hold.exists()
                    if not latest or maintenance:
                        receipt = grant.stop_receipt
                    if receipt is None and (prior.gate.owner is None or (latest and prior.gate.owner == grant.owner)):
                        receipt = prior.stop("fleet_handoff")
                verified = bool(receipt and receipt.completed.wait(self.stop_deadline_s)
                                and receipt.acknowledged_at)
        finally:
            with state.lock:
                state.changing = False
                state.blocked = not verified
                if verified:
                    state.last_motion = None
        return {"selected": robot_id, "blocked": not verified, "stop": None if last_motion is None else {
            "robot_id": last_motion[0], "request_id": receipt.request_id if receipt else None,
            "acknowledged_at": receipt.acknowledged_at if verified else None,
        }}

    def sign_out(self, session: str):
        with self.lock:
            state = self.selections.pop(session, None)
        if state:
            with state.lock:
                state.generation += 1
                if state.last_motion:
                    robot_id, grant = state.last_motion
                    self.robots[robot_id].disconnect(grant.owner)


@dataclass(frozen=True)
class RobotScope:
    fleet: FleetControl
    robot_id: str

    def binding(self, session: str) -> int | None:
        state = self.fleet.selection(session)
        if state is None:
            return None
        with state.lock:
            if state.robot_id == self.robot_id and not state.changing and not state.blocked:
                return state.generation
        return None

    def allowed(self, session: str, binding: int | None) -> bool:
        return binding is not None and binding == self.binding(session)

    @contextmanager
    def authority(self, session: str, binding: int | None):
        state = self.fleet.selection(session)
        if state is None:
            raise AssistantError("ROBOT_SELECTION_REVOKED", "Select this robot again before arming Drive.")
        with state.lock:
            if not (self.fleet.sessions.valid(session) and binding is not None and binding == state.generation
                    and state.robot_id == self.robot_id and not state.changing and not state.blocked):
                raise AssistantError("ROBOT_SELECTION_REVOKED", "Select this robot again before arming Drive.")
            yield state
