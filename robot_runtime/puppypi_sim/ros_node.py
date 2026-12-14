"""ROS 1 adapter: measured joints -> native IK -> original effort controllers.

Wall-clock command authority and latest RGB pairing are independent of Gazebo's
simulation clock. A separate read-only world-state observer supplies diagnostics;
its output never enters gait, authority, readiness, navigation or perception.
"""

import json
import os
from pathlib import Path
import sys
import threading
import time
from uuid import UUID

import cv2
import rospy
import yaml
from controller_manager_msgs.srv import ListControllers
from cv_bridge import CvBridge
from gazebo_msgs.msg import ModelStates
from sensor_msgs.msg import CameraInfo, Image, JointState
from std_msgs.msg import Float64, String
from std_srvs.srv import Empty

from puppypi_edge_relay import CommandPeer, EdgeRelayServer
from puppypi_sim.authority import MotionAuthority
from puppypi_sim.camera_model import BrownCamera, load_camera_profile
from puppypi_sim.camera_mailbox import CameraMailbox
from puppypi_sim.gait import create_backend
from puppypi_sim.kinematics import urdf_leg_solvers
from puppypi_sim.motion_observer import MotionObserver
from puppypi_sim.startup import startup_call
from puppypi_sim.vendor_sdk import VendorSdkBackend


class SimulationBridge:
    def __init__(self, config):
        self.config = config
        self.trace_control = os.environ.get("PUPPYPI_SDK_RPC_TRACE") == "1"
        receipt = json.loads(Path("/tmp/puppypi-scene/physical-model.json").read_text())
        self.chassis_collision = receipt["chassis_collision"]["shape"]
        self.lock = threading.RLock()
        self.control_ready = threading.Condition(self.lock)
        self.armed_stop_waiting = False
        self.camera = CameraMailbox(drop_every=config.get("camera_drop_every", 0))
        camera_profile = load_camera_profile(config["camera_model"])
        self.sensor_model = BrownCamera(camera_profile) if camera_profile is not None else None
        self.cv = CvBridge()
        self.intrinsics = None
        self.joints = {}
        self.joint_received = 0.0
        self.sim_stamp_ns = None
        self.fault = None
        self.backend = None
        self.targets_sent = 0
        self.last_armed_halt_admitted_unix_ns = None
        self.max_control_gap_s = 0.0
        self.control_failure_context = None
        self.recovery_state = "idle"
        self.recovery_error = None
        self.recovery_deadline = 0.0
        self.motion_observer = MotionObserver(config["diagnostic_model_name"])
        self.authority = MotionAuthority(config["command_lease_s"],
                                         config["maximum_forward_m_s"], config["maximum_yaw_rad_s"])
        self.subscriptions = [
            rospy.Subscriber("/gazebo/model_states", ModelStates, self.motion_observer.update, queue_size=1),
            rospy.Subscriber("/puppy/joint_states", JointState, self.on_joints, queue_size=1),
            rospy.Subscriber("/puppypi/rgb/image_raw", Image, self.on_image, queue_size=1, buff_size=2 ** 21),
            rospy.Subscriber("/puppypi/rgb/capture_clock", String, self.on_clock, queue_size=2),
            rospy.Subscriber("/puppypi/rgb/camera_info", CameraInfo, self.on_info, queue_size=1),
        ]
        layout = yaml.safe_load(Path("/ws/src/puppy_description/config/gazebo_control.yaml").read_text())["puppy"]
        self.publishers = {v["joint"]: rospy.Publisher("/puppy/" + k + "/command", Float64, queue_size=1)
                           for k, v in layout.items() if "joint" in v}
        self.server = EdgeRelayServer(lambda: self.frame_bundle()[0], self.apply, self.halt,
                                      port=config["relay_port"], watchdog_timeout_s=config["command_lease_s"],
                                      get_frame_bundle_fn=self.frame_bundle,
                                      max_clients=config["relay_max_clients"],
                                      client_timeout_s=config["relay_client_timeout_s"])

    def on_joints(self, message):
        with self.lock:
            self.joints = dict(zip(message.name, message.position))
            self.sim_stamp_ns = message.header.stamp.to_nsec()
            self.joint_received = time.monotonic()
            if self.armed_stop_waiting:
                self.control_ready.notify()

    def on_info(self, message):
        with self.lock:
            self.intrinsics = {"width": message.width, "height": message.height, "K": list(message.K),
                               "D": list(message.D), "frame_id": message.header.frame_id,
                               "provenance": "actual_gazebo_ros_camera_info_virtual_mount_v1"}

    def camera_fault(self, error):
        if self.recovery_state in {"pending", "checking"}:
            self.fail_recovery("Camera contract failed during recovery")
        self.fault = "CAMERA_CONTRACT_FAILED: " + str(error)
        self.authority.revoke(self.fault)

    def on_image(self, message):
        with self.lock:
            try:
                self.camera.image(message.header.stamp.to_nsec(), message)
            except ValueError as error:
                self.camera_fault(error)

    def on_clock(self, message):
        with self.lock:
            try:
                self.camera.clock(json.loads(message.data))
            except (TypeError, ValueError) as error:
                self.camera_fault(error)

    def healthy(self, now):
        return self.readiness_issue(now, self.camera.age(time.time_ns())) is None

    def readiness_issue(self, now, camera_age):
        if self.fault:
            return {"reason": "controller_fault"}
        if self.backend is None or not self.backend.ready:
            return {"reason": "controller_initializing"}
        joint_age = now - self.joint_received
        feedback_limit = self.config["feedback_timeout_s"]
        if not 0 <= joint_age <= feedback_limit:
            return {"reason": "joint_feedback_unavailable", "age_s": joint_age, "limit_s": feedback_limit}
        if camera_age is None:
            return {"reason": "camera_unverified"}
        camera_limit = self.config["camera_max_age_s"]
        if not camera_age <= camera_limit:
            return {"reason": "camera_frame_expired", "age_s": camera_age, "limit_s": camera_limit}
        if not self.intrinsics:
            return {"reason": "camera_intrinsics_unavailable"}
        return None

    def halt(self):
        # No solver, image conversion, ROS wait or socket operation on this path.
        with self.lock:
            was_armed = self.authority.epoch is not None
            if was_armed:
                self.last_armed_halt_admitted_unix_ns = time.time_ns()
            self.authority.revoke("stop_or_transport_loss")
            if self.backend and hasattr(self.backend, "request_halt"):
                self.backend.request_halt()
                if was_armed and not self.fault:
                    self.armed_stop_waiting = True
                    self.control_ready.notify()

    def wait_for_control_cycle(self, previous_stamp, regular_tick, allow_early_stop):
        def stop_has_new_feedback():
            return (allow_early_stop and self.armed_stop_waiting and not self.fault and previous_stamp is not None and
                    self.sim_stamp_ns is not None and self.sim_stamp_ns > previous_stamp)

        with self.control_ready:
            self.control_ready.wait_for(stop_has_new_feedback, max(0., regular_tick - time.monotonic()))

    def apply(self, payload):
        with self.lock:
            now = time.monotonic()
            if payload.get("profile") != self.config["profile"]:
                self.authority.revoke("invalid_profile")
                raise ValueError("Wrong simulation command profile")
            op = payload.get("op")
            if op == "halt":
                self.halt()
                return CommandPeer.RELEASED
            elif op == "maintenance_halt":
                receipt_id = str(UUID(payload["request_id"]))
                self.halt()
                request_halt = getattr(self.backend, "request_halt", None)
                if request_halt is None or not self.backend.ready or self.fault:
                    raise ValueError("Original SDK is not ready to confirm maintenance zero")
                request_halt(receipt_id)
                return CommandPeer.RELEASED
            elif op == "recover_sdk":
                if self.recovery_state in {"pending", "checking"}:
                    return CommandPeer.RELEASED
                if not self.can_recover_sdk():
                    raise ValueError("This simulator fault requires a host restart")
                self.halt()
                self.recovery_state = "pending"
                return CommandPeer.RELEASED
            elif op == "arm":
                issue = self.readiness_issue(now, self.camera.age(time.time_ns()))
                if self.trace_control and (issue is not None or self.authority.epoch is not None):
                    print(json.dumps({"event": "simulator_arm_rejected", "wall_unix_ns": time.time_ns(),
                                      "readiness": issue, "already_armed": self.authority.epoch is not None,
                                      "authority_reason": self.authority.reason,
                                      "camera_sequence": self.camera.sequence,
                                      "unpaired_replacements": self.camera.replaced}), flush=True)
                self.authority.arm(payload["epoch"], now, ready=issue is None)
            elif op == "drive":
                if not self.healthy(now):
                    self.authority.revoke("sensor_or_backend_unavailable")
                    raise ValueError("Simulation sensor/backend not ready")
                velocity = payload["velocity_fields"]
                if float(velocity.get("y", 0)) != 0:
                    self.authority.revoke("unsupported_lateral_command")
                    raise ValueError("The selected planar backend does not support strafe")
                self.authority.drive(payload["epoch"], payload["sequence"],
                                     float(velocity["x"]) / 100, float(velocity["yaw_rate"]), now)
                if hasattr(self.backend, "accept_command"):
                    self.backend.accept_command("{}:{}".format(payload["epoch"], payload["sequence"]),
                                                float(velocity["x"]) / 100, float(velocity["yaw_rate"]))
            else:
                self.authority.revoke("invalid_operation")
                raise ValueError("Unknown simulation command operation")

    def can_recover_sdk(self):
        return (self.recovery_state == "idle"
                and self.fault == "LOCOMOTION_FAILED: ORIGINAL_SDK_FAILED: timed out"
                and getattr(self.backend, "recoverable", False))

    def fail_recovery(self, error):
        self.recovery_state = "failed"
        self.recovery_error = str(error)
        rospy.logerr("SDK zero-only recovery failed: %s", self.recovery_error)

    def begin_sdk_recovery(self, now):
        # Called only by the simulator loop. The network endpoint admits one
        # request and returns immediately. Motion stays revoked during I/O.
        with self.lock:
            if self.recovery_state != "pending":
                return False
            self.recovery_state = "checking"
            self.recovery_deadline = now + self.config["vendor_sdk_recovery_settle_s"]
        try:
            self.backend.recover_stopped()
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            with self.lock:
                self.fail_recovery(error)
        return True

    def frame_bundle(self):
        with self.lock:
            now = time.monotonic()
            self.authority.tick(now)
            latest = self.camera.latest
            camera_age = self.camera.age(time.time_ns())
            readiness = self.readiness_issue(now, camera_age)
            ready = readiness is None
            if not ready:
                self.authority.revoke(self.fault or "sensor_or_backend_unavailable")
            metadata = {
                "sequence": latest[0] if latest else 0,
                "age_s": camera_age,
                "freshness_verified": camera_age is not None,
                "timestamp_basis": "gazebo_render_callback_wall_clock",
                "source": "gazebo_classic_rgb_original_ros_camera_with_clock_wrapper",
                "calibration_id": "authored_gazebo_camera_mount_v2:" + self.config["camera_model"],
                "intrinsics": self.sensor_model.intrinsics() if self.sensor_model else self.intrinsics,
                "camera_model": self.config["camera_model"],
                "sensor_method": "Gazebo ideal projection + original OpenCV Brown remap" if self.sensor_model else "authored ideal Gazebo camera",
                "simulation": {
                    "profile": self.config["profile"], "scene": self.config["scene"], "backend": self.config["backend"],
                    "camera_model": self.config["camera_model"],
                    "method": self.backend.method if self.backend else None,
                    "model": "hiwonder_vm_puppy_description", "physical_model": self.config["physical_model"],
                    "chassis_collision": self.chassis_collision,
                    "physics_render": "gazebo_classic",
                    "ready": ready, "readiness": readiness, "fault": self.fault,
                    "authority_epoch": self.authority.epoch, "authority_reason": self.authority.reason,
                    "last_armed_halt_admitted_unix_ns": self.last_armed_halt_admitted_unix_ns,
                    "joint_age_s": now - self.joint_received,
                    "targets_sent": self.targets_sent, "unpaired_replacements": self.camera.replaced,
                    "camera_callbacks": self.camera.received, "camera_omissions": self.camera.omitted,
                    "camera_drop_every": self.camera.drop_every,
                    "max_control_gap_s": self.max_control_gap_s,
                    "control_failure_context": self.control_failure_context,
                    "recovery": {"available": self.can_recover_sdk(), "state": self.recovery_state,
                                 "error": self.recovery_error},
                    "backend_status": self.backend.status() if self.backend else None,
                    "diagnostic_motion": self.motion_observer.snapshot(),
                },
            }
            if latest:
                metadata.update(latest[2])
                metadata["schema_version"] = 2
                message = latest[1]
            else:
                message = None
        # Only the camera thread does image conversion/JPEG; control never waits.
        frame = None if message is None else self.cv.imgmsg_to_cv2(message, desired_encoding="bgr8")
        if frame is not None and self.sensor_model is not None:
            frame = self.sensor_model.render(frame)
        return frame, metadata

    def run(self):
        timeout = self.config["startup_timeout_s"]
        deadline = time.monotonic() + timeout
        def remaining():
            budget = deadline - time.monotonic()
            if budget <= 0:
                raise RuntimeError("SIMULATION_STARTUP_TIMEOUT: controllers/feedback unavailable")
            return budget

        print("Simulation startup: waiting for loaded control plugin", flush=True)
        rospy.wait_for_service("/gazebo/unpause_physics", timeout=remaining())
        rospy.wait_for_service("/puppy/controller_manager/list_controllers", timeout=remaining())
        # Model/plugin loading can restore the initial paused state. Unpause
        # AFTER the control plugin exists, before waiting for its switch/feedback.
        print("Simulation startup: unpausing loaded model", flush=True)
        startup_call("unpause_physics", rospy.ServiceProxy("/gazebo/unpause_physics", Empty),
                     min(remaining(), self.config["startup_rpc_timeout_s"]))
        listing = rospy.ServiceProxy("/puppy/controller_manager/list_controllers", ListControllers)
        print("Simulation startup: waiting for actual joint feedback", flush=True)
        while not rospy.is_shutdown():
            remaining()
            # A switch can hold controller-manager's lock until a physics tick.
            # Do not issue its list RPC before observing those real ticks.
            if not self.joints:
                time.sleep(.05)
                continue
            controllers = startup_call("list_controllers", listing,
                                       min(remaining(), self.config["startup_rpc_timeout_s"])).controller
            if (len([c for c in controllers if c.state == "running"]) == 9 and self.joints and
                    all(p.get_num_connections() > 0 for p in self.publishers.values())):
                break
            time.sleep(.05)
        if rospy.is_shutdown():
            raise RuntimeError("Simulation startup cancelled")
        print("Simulation startup: controllers and feedback ready", flush=True)
        solvers = (urdf_leg_solvers("/opt/puppypi/lib/libpuppypi_kdl.so",
                                   rospy.get_param("/robot_description"), self.config)
                   if self.config["backend"] == "custom_kdl_trot_v1" else {})
        try:
            self.backend = create_backend(self.config["backend"], self.config, solvers,
                                          rospy.get_param("/robot_description"))
            self.server.start()
            previous = None
            regular_tick = time.monotonic()
            expedited_tick_used = False
            while not rospy.is_shutdown():
                cycle = time.monotonic()
                scheduled_tick = regular_tick
                if cycle >= scheduled_tick:
                    regular_tick = cycle + self.config["control_period_s"]
                    expedited_tick_used = False
                else:
                    expedited_tick_used = True
                with self.lock:
                    now, stamp = time.monotonic(), self.sim_stamp_ns
                    joints, joint_received = dict(self.joints), self.joint_received
                    age = now - joint_received
                    velocity = self.authority.tick(now)
                    if age > self.config["feedback_timeout_s"] or (self.backend.ready and not self.healthy(now)):
                        self.authority.revoke(self.fault or "sensor_stale")
                        velocity = (0.0, 0.0)
                    epoch = self.authority.epoch
                if self.begin_sdk_recovery(cycle):
                    # Elapsed ticks during the broken channel are not new work.
                    previous = stamp
                    continue
                with self.lock:
                    checking = self.recovery_state == "checking"
                    if checking and cycle >= self.recovery_deadline:
                        self.fail_recovery("Stopped joint feedback did not converge before the recovery deadline")
                        checking = False
                    sample_targets = not self.fault or checking
                if sample_targets and stamp is not None:
                    if previous is None:
                        previous = stamp
                    elif stamp > previous:
                        elapsed_ns = stamp - previous
                        elapsed_s = elapsed_ns / 1_000_000_000
                        self.max_control_gap_s = max(self.max_control_gap_s, elapsed_s)
                        try:
                            # Capture admitted intent and authority under the
                            # same lock; a newer command must wait for the next
                            # tick rather than be discarded with an old velocity.
                            with self.lock:
                                now = time.monotonic()
                                velocity = self.authority.tick(now)
                                epoch = self.authority.epoch
                                stop_advance_ms = (
                                    1000 * max(0., scheduled_tick - now) if self.armed_stop_waiting else 0.
                                )
                                self.armed_stop_waiting = False
                                self.backend.command(*velocity, now)
                            targets = self.backend.step(elapsed_s, joints, age, now)
                            with self.lock:
                                if targets.halt_confirmed and self.armed_stop_waiting:
                                    # A halt admitted after staging can be claimed by this same sample.
                                    self.armed_stop_waiting = self.backend.has_pending_halt()
                                self.authority.tick(time.monotonic())
                                if (self.authority.can_publish_targets(epoch, targets) and
                                        (not self.fault or self.recovery_state == "checking")):
                                    for name, angle in targets.positions.items():
                                        self.publishers[name].publish(angle)
                                    self.targets_sent += 1
                                    if isinstance(self.backend, VendorSdkBackend) and not targets.moving:
                                        self.backend.record_stop_target_publication(
                                            stop_advance_ms=stop_advance_ms if targets.halt_confirmed else 0.,
                                        )
                                    if self.recovery_state == "checking" and self.backend.ready:
                                        if time.monotonic() >= self.recovery_deadline:
                                            self.fail_recovery("Recovery deadline exceeded")
                                        elif (joint_received > self.backend.started and
                                              all(abs(joints[name] - target) <= self.config["joint_ready_tolerance_rad"]
                                                  for name, target in targets.positions.items())):
                                            self.fault = None
                                            self.recovery_state = "succeeded"
                                            self.authority.revoke("sdk_recovered_disarmed")
                                            rospy.loginfo("SDK zero acknowledged and stopped joint targets reached; disarmed")
                                elif self.authority.epoch is None:
                                    self.backend.stop()
                        except RuntimeError as error:
                            with self.lock:
                                if checking:
                                    self.fail_recovery(error)
                                else:
                                    self.recovery_state = "idle"
                                    self.recovery_error = None
                                    self.armed_stop_waiting = False
                                    self.fault = "LOCOMOTION_FAILED: " + str(error)
                                    self.control_failure_context = {"sim_dt_s": elapsed_s, "sim_dt_ns": elapsed_ns,
                                                                    "joint_age_s": age,
                                                                    "maximum_step_s": self.config["maximum_step_s"],
                                                                    "wall_unix_ns": time.time_ns()}
                                self.authority.revoke(self.fault)
                            rospy.logerr(self.fault)
                        previous = stamp
                    elif stamp < previous:
                        with self.lock:
                            if checking:
                                self.fail_recovery("Simulation clock reset during recovery")
                            self.fault = "SIMULATION_CLOCK_RESET: restart required"
                            self.authority.revoke(self.fault)
                self.wait_for_control_cycle(previous, regular_tick, allow_early_stop=not expedited_tick_used)
        finally:
            self.halt()
            self.server.stop()
            if self.backend and hasattr(self.backend, "close"):
                self.backend.close()
            for solver in solvers.values():
                solver.close()


def main():
    config = json.loads(Path(sys.argv[1]).read_text())
    opencv_threads = os.environ.get("PUPPYPI_BRIDGE_OPENCV_THREADS")
    if opencv_threads is not None:
        threads = int(opencv_threads)
        if threads < 1:
            raise ValueError("The OpenCV bridge thread limit must be positive.")
        cv2.setNumThreads(threads)
        actual = cv2.getNumThreads()
        if actual != threads:
            raise RuntimeError(f"OpenCV reported {actual} threads after selecting {threads}.")
        print(json.dumps({"event": "bridge_opencv_threads", "threads": actual,
                          "opencv": cv2.__version__}), flush=True)
    # ROS's time-zero initialization otherwise blocks while Gazebo is paused.
    rospy.init_node("puppypi_sim_bridge", disable_rostime=True)
    SimulationBridge(config).run()


if __name__ == "__main__":
    main()
