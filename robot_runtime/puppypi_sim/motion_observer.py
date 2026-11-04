"""Read-only Gazebo world-state diagnostics, completely outside motion control."""

import math
import threading
import time


class MotionObserver:
    def __init__(self, model_name):
        self.model_name = model_name
        self.lock = threading.Lock()
        self.value = None
        self.received_monotonic = None

    def update(self, message):
        try:
            index = message.name.index(self.model_name)
            pose, twist = message.pose[index], message.twist[index]
            q = pose.orientation
            yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
            values = [pose.position.x, pose.position.y, pose.position.z, yaw,
                      twist.linear.x, twist.linear.y, twist.angular.z]
            if not all(math.isfinite(v) for v in values):
                raise ValueError("Invalid model-state measurement")
            value = {
                "source": "gazebo_model_states_world_diagnostic_only",
                "model": self.model_name,
                "received_unix_ns": time.time_ns(),
                "timestamp_basis": "callback_receipt_no_source_header",
                "pose": dict(zip(["x_m", "y_m", "z_m", "yaw_rad"], values[:4])),
                "twist": dict(zip(["vx_m_s", "vy_m_s", "yaw_rad_s"], values[4:])),
            }
        except (ValueError, IndexError, AttributeError):
            value = None
        with self.lock:
            self.value = value
            self.received_monotonic = time.monotonic() if value else None

    def snapshot(self):
        with self.lock:
            if self.value is None:
                return None
            return {**self.value, "age_s": time.monotonic() - self.received_monotonic}
