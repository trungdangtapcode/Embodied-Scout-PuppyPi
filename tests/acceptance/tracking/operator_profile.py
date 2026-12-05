"""Attribute CPU time to original Cutie calls in the recorded-input diagnostic."""

from collections import Counter
from contextlib import ExitStack, contextmanager, nullcontext
from functools import wraps
from unittest.mock import patch


class CpuOperatorTrace:
    frame_prefix = "scout.live."
    stage_prefix = "scout.cutie."
    core_scope = "scout.cutie_step"

    def __init__(self, path):
        self.path = path

    def _wrap(self, method, scope):
        @wraps(method)
        def recorded(*args, **kwargs):
            with self.torch.profiler.record_function(scope):
                return method(*args, **kwargs)

        return recorded

    @contextmanager
    def record(self, models):
        self.torch = models.torch
        model = models.model
        memory = models.processor.memory
        original_calls = (
            (model, "encode_image", "image_encoder"),
            (model, "transform_key", "key_projection"),
            (memory, "read", "memory_read"),
            (model, "segment", "mask_prediction"),
            (model, "encode_mask", "memory_mask_encoder"),
            (memory, "add_memory", "memory_update"),
        )
        with ExitStack() as stack:
            for owner, name, stage in original_calls:
                wrapped = self._wrap(getattr(owner, name), self.stage_prefix + stage)
                stack.enter_context(patch.object(owner, name, wrapped))
            processor = models.processor
            stack.enter_context(patch.object(processor, "step", self._wrap(processor.step, self.core_scope)))
            self.profiler = stack.enter_context(self.torch.profiler.profile(
                activities=[self.torch.profiler.ProfilerActivity.CPU]
            ))
            yield
        self.profiler.export_chrome_trace(str(self.path))

    def frame(self, item):
        if item["stream_phase_at_claim"] == "live":
            return self.torch.profiler.record_function(self.frame_prefix + str(item["sequence"]))
        return nullcontext()

    def statistics(self):
        frames = []
        for event in self.profiler.events():
            if not event.name.startswith(self.frame_prefix):
                continue
            core, = (child for child in event.cpu_children if child.name == self.core_scope)
            stages = Counter()
            operator_us = Counter()
            operator_count = Counter()
            children = list(event.cpu_children)
            while children:
                child = children.pop()
                children.extend(child.cpu_children)
                if child.name.startswith(self.stage_prefix):
                    stages[child.name.removeprefix(self.stage_prefix)] += child.cpu_time_total
                elif child.name.startswith("aten::"):
                    operator_us[child.name] += child.self_cpu_time_total
                    operator_count[child.name] += 1
            if not stages or not operator_count:
                raise ValueError("Missing original Cutie regions or CPU operators in the trace.")
            remaining = core.cpu_time_total - sum(stages.values())
            if remaining < 0:
                raise ValueError("Original Cutie profiling regions overlapped within a frame.")
            frames.append({
                "sequence": int(event.name.removeprefix(self.frame_prefix)),
                "interval_ms": event.cpu_time_total / 1000,
                "pre_model_ms": (core.time_range.start - event.time_range.start) / 1000,
                "post_model_ms": (event.time_range.end - core.time_range.end) / 1000,
                "stage_ms": {name: duration / 1000 for name, duration in sorted(stages.items())},
                "remaining_ms": remaining / 1000,
                "operators": [{"name": name, "calls": operator_count[name], "self_ms": us / 1000}
                              for name, us in operator_us.most_common()],
            })
        return frames
