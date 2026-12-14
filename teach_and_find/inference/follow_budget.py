"""Immutable limits captured once for one explicit single-target Follow run."""

from dataclasses import dataclass

from teach_and_find.config import exploration_defaults


@dataclass(frozen=True)
class FollowBudget:
    revision: int
    max_loops: int
    max_loops_per_target: int
    inference_hz: float
    max_duration_s: int

    @classmethod
    def capture(cls, profiles):
        record = profiles.read() if profiles else None
        settings = record.settings.model_dump() if record else exploration_defaults()
        vla = settings["vla"]
        return cls(
            record.revision if record else 0,
            vla["max_loops"],
            vla["max_loops_per_target"],
            vla["inference_hz"],
            settings["exploration"]["max_duration_s"],
        )

    @property
    def limit(self) -> int:
        return min(self.max_loops, self.max_loops_per_target)

    @property
    def possible_calls(self) -> int:
        # The first call can start immediately. The rate has one decimal place.
        tenths = self.max_duration_s * round(self.inference_hz * 10)
        return min(self.limit, (tenths + 9) // 10)

    @property
    def limit_reason(self) -> str:
        return "vla_loop_limit" if self.limit == self.max_loops else "vla_target_limit"
