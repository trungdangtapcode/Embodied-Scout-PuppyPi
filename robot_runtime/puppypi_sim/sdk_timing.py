"""Read-only timing of the bridge thread around an original SDK response."""

from pathlib import Path
from resource import RUSAGE_THREAD, getrusage
import threading
import time


def receiver_schedule():
    usage = getrusage(RUSAGE_THREAD)
    result = {
        "voluntary_context_switches": usage.ru_nvcsw,
        "involuntary_context_switches": usage.ru_nivcsw,
    }
    try:
        runtime, wait, slices = map(int, Path("/proc/thread-self/schedstat").read_text().split())
    except (OSError, ValueError):
        return result
    result.update(scheduled_cpu_ns=runtime, runqueue_wait_ns=wait, timeslices=slices)
    return result


class SdkReceiveTrace:
    def __init__(self):
        self.marks = {}
        self.before_wait = {}

    def mark(self, phase, at=None):
        self.marks[phase] = {
            "monotonic": time.monotonic() if at is None else at,
            "thread_cpu_ns": time.thread_time_ns(),
        }

    def begin_wait(self):
        self.before_wait = receiver_schedule()
        self.mark("receive_started")

    def header(self):
        self.mark("header_parsed")

    def failure(self, stage, deadline, sent, failed):
        self.mark("failure", failed)
        after = receiver_schedule()
        return {
            "event": "sdk_bridge_receive_failed",
            "stage": stage,
            "deadline_monotonic": deadline,
            "request_sent_monotonic": sent,
            "native_thread_id": threading.get_native_id(),
            "marks": self.marks,
            "receiver_schedule_delta": {
                key: after[key] - value for key, value in self.before_wait.items() if key in after
            },
        }
