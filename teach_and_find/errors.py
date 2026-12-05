"""Project-owned errors shared by domain rules and infrastructure adapters."""


class AssistantError(ValueError):
    """Stable error code for operator-facing adapters."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class SearchOwnerSessionEnded(AssistantError):
    """The session that delegated Search motion no longer authorizes it."""

    code = "SEARCH_OWNER_SESSION_ENDED"
    stop_reason = "search_owner_session_ended"

    def __init__(self) -> None:
        super().__init__(self.code, "The operator session that requested this search ended.")


class CommissioningBurstEnded(RuntimeError):
    """The motion limit rejected the command and the controller acknowledged zero publication."""


class MotionDispatchRevoked(RuntimeError):
    """Motion authority ended before a prepared command was committed to transport."""
