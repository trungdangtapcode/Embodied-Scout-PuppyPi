"""Project-owned classical gait; native KDL solves the actual URDF chains.

Targets drive Gazebo effort controllers. This policy never sets body pose and
does not consume simulator ground truth. No Hiwonder gait SDK or RL is claimed.
"""

from dataclasses import dataclass
import math
from typing import Protocol


LEGS = ("lf", "rf", "lb", "rb")


class LocomotionFault(RuntimeError):
    pass


class LocomotionBackend(Protocol):
    """Replaceable backend contract, independent of ROS, cameras and transport."""

    def command(self, forward_m_s, yaw_rad_s, received_monotonic): ...
    def step(self, elapsed_sim_s, measured_joints, feedback_age_s, now_monotonic): ...
    def stop(self): ...
    def status(self): ...


@dataclass(frozen=True)
class JointTargets:
    positions: dict
    method: str
    moving: bool
    halt_confirmed: bool = False


class ClassicalKdlTrot:
    method = "project_classical_planar_trot_with_original_kdl_ik_v1"

    def __init__(self, config, solvers):
        if set(solvers) != set(LEGS):
            raise LocomotionFault("All four native URDF leg solvers are required")
        self.config = config
        self.solvers = solvers
        self.home = {}
        self.forward = {}
        self.angles = {}
        self.offset = {leg: 0.0 for leg in LEGS}
        self.swing_start = {}
        self.phase = 0.0
        self.phase_index = 0
        self.velocity = (0.0, 0.0)
        self.received_at = None
        self.fault = None
        self.ready = False
        nominal = (config["nominal_hip_rad"], config["nominal_knee_rad"])
        for leg, solver in solvers.items():
            self.home[leg] = solver.forward(nominal)
            axis = solver.axis()
            norm = math.hypot(axis[0], axis[1])
            if norm < .99 or abs(axis[2]) > .001:
                raise LocomotionFault("The selected gait requires horizontal, planar leg axes")
            # Respect the exact rounded URDF rotation instead of forcing a
            # body-x trajectory outside the leg's actual reachable plane.
            self.forward[leg] = (axis[1] / norm, -axis[0] / norm, 0.0)
            self.angles[leg] = nominal

    def command(self, forward_m_s, yaw_rad_s, received_monotonic):
        values = (forward_m_s, yaw_rad_s, received_monotonic)
        if not all(math.isfinite(value) for value in values):
            self.fail("NONFINITE_COMMAND")
        if (abs(forward_m_s) > self.config["maximum_forward_m_s"] or
                abs(yaw_rad_s) > self.config["maximum_yaw_rad_s"]):
            self.fail("COMMAND_OUT_OF_RANGE")
        if self.fault:
            raise LocomotionFault(self.fault)
        if not self.ready and (forward_m_s or yaw_rad_s):
            raise LocomotionFault("Standing initialization has not completed")
        self.velocity = (forward_m_s, yaw_rad_s)
        self.received_at = received_monotonic

    def fail(self, reason):
        self.fault = reason
        self.stop()
        raise LocomotionFault(reason)

    def stop(self):
        self.velocity = (0.0, 0.0)
        self.received_at = None

    def status(self):
        return {"method": self.method, "ready": self.ready and not self.fault,
                "fault": self.fault, "desired_velocity": list(self.velocity)}

    def step(self, elapsed_sim_s, measured_joints, feedback_age_s, now_monotonic):
        if self.fault:
            raise LocomotionFault(self.fault)
        if not 0 < elapsed_sim_s <= self.config["maximum_step_s"]:
            self.fail("INVALID_OR_MISSED_CONTROL_PERIOD")
        if not 0 <= feedback_age_s <= self.config["feedback_timeout_s"]:
            self.fail("STALE_JOINT_FEEDBACK")
        if self.received_at is not None and now_monotonic - self.received_at > self.config["command_lease_s"]:
            self.stop()
        try:
            measured = {leg: (measured_joints[leg + "_joint1"], measured_joints[leg + "_joint2"]) for leg in LEGS}
        except KeyError:
            self.fail("MISSING_JOINT_FEEDBACK")
        if not all(math.isfinite(q) for pair in measured.values() for q in pair):
            self.fail("NONFINITE_JOINT_FEEDBACK")
        if not self.ready:
            self.angles = dict(measured)
        moving = self.ready and any(self.velocity)
        dt = elapsed_sim_s
        overlap, swing = self.config["overlap_s"], self.config["swing_s"]
        lengths = (overlap, swing, overlap, swing)
        if moving:
            self.phase += dt
            if self.phase >= lengths[self.phase_index]:
                self.phase -= lengths[self.phase_index]
                self.phase_index = (self.phase_index + 1) % 4
                self.swing_start = dict(self.offset)
        else:
            self.phase = 0.0
            self.phase_index = 0
            self.swing_start = {}
        result = {}
        for index, leg in enumerate(LEGS):
            lift = 0.0
            if moving:
                speed = self.velocity[0] - self.config["yaw_stride_gain"] * self.velocity[1] * self.home[leg][1]
                flight = ((self.phase_index == 1 and index in (0, 3)) or
                          (self.phase_index == 3 and index in (1, 2)))
                if flight:
                    progress = self.phase / swing
                    smooth = progress * progress * (3 - 2 * progress)
                    touchdown = speed * (2 * overlap + swing) / 2
                    start = self.swing_start[leg]
                    self.offset[leg] = start + smooth * (touchdown - start)
                    lift = self.config["foot_clearance_m"] * (1 - math.cos(2 * math.pi * progress)) / 2
                else:
                    self.offset[leg] -= speed * dt
            else:
                # Zero body-velocity intent: return feet toward neutral at a
                # bounded rate. This posture settling is not instantaneous
                # measured stopping of the floating body.
                maximum = self.config["maximum_forward_m_s"] * dt
                self.offset[leg] -= max(-maximum, min(maximum, self.offset[leg]))
            target = [self.home[leg][i] + self.offset[leg] * self.forward[leg][i] +
                      (lift if i == 2 else 0.0) for i in range(3)]
            try:
                solved = self.solvers[leg].solve(self.angles[leg], target)
            except RuntimeError as error:
                self.fail("NATIVE_KINEMATICS_FAILED: " + str(error))
            rate = self.config["joint_rate_rad_s"] * dt
            commanded = tuple(old + max(-rate, min(rate, new - old))
                              for old, new in zip(self.angles[leg], solved))
            self.angles[leg] = commanded
            result[leg + "_joint1"], result[leg + "_joint2"] = commanded
        self.ready = all(abs(measured[leg][i] - self.angles[leg][i]) < self.config["joint_ready_tolerance_rad"] and
                         abs(self.angles[leg][i] - self.config["nominal_hip_rad" if i == 0 else "nominal_knee_rad"]) < self.config["joint_ready_tolerance_rad"]
                         for leg in LEGS for i in range(2)) if not self.ready else self.ready
        return JointTargets(result, self.method, bool(moving))


def create_backend(name, config, solvers, urdf=None):
    if name == "hiwonder_sdk_qemu_v1":
        from .vendor_sdk import VendorSdkBackend
        return VendorSdkBackend(config, urdf)
    if name == "custom_kdl_trot_v1":
        return ClassicalKdlTrot(config, solvers)
    if name == "hiwonder_sdk":
        raise LocomotionFault("HIWONDER_SDK_UNAVAILABLE: no vendor SDK implementation is installed")
    raise LocomotionFault("UNKNOWN_LOCOMOTION_BACKEND: " + str(name))
