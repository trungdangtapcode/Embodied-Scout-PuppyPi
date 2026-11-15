"""ROS 1 adapter: measured joints -> native IK -> original effort controllers.

Wall-clock command authority and latest RGB pairing are independent of Gazebo's
simulation clock. A separate read-only world-state observer supplies diagnostics;
its output never enters gait, authority, readiness, navigation or perception.
"""

import json
from pathlib import Path
import sys
import threading
import time

import rospy
import yaml
from controller_manager_msgs.srv import ListControllers
from cv_bridge import CvBridge
from gazebo_msgs.msg import ModelStates
from sensor_msgs.msg import CameraInfo, Image, JointState
from std_msgs.msg import Float64, String
from std_srvs.srv import Empty

from puppypi_edge_relay import EdgeRelayServer
from puppypi_sim.authority import MotionAuthority
from puppypi_sim.camera_model import BrownCamera, load_camera_profile
from puppypi_sim.camera_mailbox import CameraMailbox
from puppypi_sim.gait import create_backend
from puppypi_sim.kinematics import urdf_leg_solvers
from puppypi_sim.motion_observer import MotionObserver
from puppypi_sim.startup import startup_call


class SimulationBridge:
    def __init__(self, config):
        self.config = config
        self.lock = threading.RLock()
        self.camera = CameraMailbox()
        camera_profile = load_camera_profile(config["camera_model"])
        self.sensor_model = BrownCamera(camera_profile) if camera_profile is not None else None
        self.cv = CvBridge()
        self.intrinsics = None
        self.joints = {}
        self.joint_received = 0.0
        self.sim_stamp = None
        self.fault = None
        self.backend = None
        self.targets_sent = 0
        self.max_control_gap_s = 0.0
        self.control_failure_context = None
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
            self.sim_stamp = message.header.stamp.to_sec()
            self.joint_received = time.monotonic()

    def on_info(self, message):
        with self.lock:
            self.intrinsics = {"width": message.width, "height": message.height, "K": list(message.K),
                               "D": list(message.D), "frame_id": message.header.frame_id,
                               "provenance": "actual_gazebo_ros_camera_info_virtual_mount_v1"}

    def camera_fault(self, error):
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
        age = self.camera.age(time.time_ns())
        return bool(not self.fault and self.backend and self.backend.ready and
                    0 <= now - self.joint_received <= self.config["feedback_timeout_s"] and
                    age is not None and age <= self.config["camera_max_age_s"] and self.intrinsics)

    def halt(self):
        # No solver, image conversion, ROS wait or socket operation on this path.
        with self.lock:
            self.authority.revoke("stop_or_transport_loss")
            if self.backend and hasattr(self.backend, "request_halt"):
                self.backend.request_halt()

    def apply(self, payload):
        with self.lock:
            now = time.monotonic()
            if payload.get("profile") != self.config["profile"]:
                self.authority.revoke("invalid_profile")
                raise ValueError("Wrong simulation command profile")
            op = payload.get("op")
            if op == "halt":
                self.halt()
            elif op == "arm":
                self.authority.arm(payload["epoch"], now, self.healthy(now))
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

    def frame_bundle(self):
        with self.lock:
            now = time.monotonic()
            self.authority.tick(now)
            latest = self.camera.latest
            ready = self.healthy(now)
            if not ready:
                self.authority.revoke(self.fault or "sensor_or_backend_unavailable")
            metadata = {
                "sequence": latest[0] if latest else 0,
                "age_s": self.camera.age(time.time_ns()),
                "freshness_verified": latest is not None and self.camera.age(time.time_ns()) is not None,
                "timestamp_basis": "gazebo_render_callback_wall_clock",
                "source": "gazebo_classic_rgb_original_ros_camera_with_clock_wrapper",
                "calibration_id": "authored_gazebo_camera_mount_v1:" + self.config["camera_model"],
                "intrinsics": self.sensor_model.intrinsics() if self.sensor_model else self.intrinsics,
                "camera_model": self.config["camera_model"],
                "sensor_method": "Gazebo ideal projection + original OpenCV Brown remap" if self.sensor_model else "authored ideal Gazebo camera",
                "simulation": {
                    "profile": self.config["profile"], "scene": self.config["scene"], "backend": self.config["backend"],
                    "camera_model": self.config["camera_model"],
                    "method": self.backend.method if self.backend else None,
                    "model": "hiwonder_vm_puppy_description", "physical_model": self.config["physical_model"],
                    "physics_render": "gazebo_classic",
                    "ready": ready, "fault": self.fault,
                    "authority_epoch": self.authority.epoch, "authority_reason": self.authority.reason,
                    "joint_age_s": now - self.joint_received,
                    "targets_sent": self.targets_sent, "unpaired_replacements": self.camera.replaced,
                    "max_control_gap_s": self.max_control_gap_s,
                    "control_failure_context": self.control_failure_context,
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
            while not rospy.is_shutdown():
                cycle = time.monotonic()
                with self.lock:
                    now, stamp = time.monotonic(), self.sim_stamp
                    joints, age = dict(self.joints), now - self.joint_received
                    velocity = self.authority.tick(now)
                    if age > self.config["feedback_timeout_s"] or (self.backend.ready and not self.healthy(now)):
                        self.authority.revoke(self.fault or "sensor_stale")
                        velocity = (0.0, 0.0)
                    epoch = self.authority.epoch
                if not self.fault and stamp is not None:
                    if previous is None:
                        previous = stamp
                    elif stamp > previous:
                        self.max_control_gap_s = max(self.max_control_gap_s, stamp - previous)
                        try:
                            # Capture admitted intent and authority under the
                            # same lock; a newer command must wait for the next
                            # tick rather than be discarded with an old velocity.
                            with self.lock:
                                now = time.monotonic()
                                velocity = self.authority.tick(now)
                                epoch = self.authority.epoch
                                self.backend.command(*velocity, now)
                            targets = self.backend.step(stamp - previous, joints, age, now)
                            with self.lock:
                                self.authority.tick(time.monotonic())
                                if self.authority.epoch == epoch:
                                    for name, angle in targets.positions.items():
                                        self.publishers[name].publish(angle)
                                    self.targets_sent += 1
                                elif self.authority.epoch is None:
                                    self.backend.stop()
                        except RuntimeError as error:
                            with self.lock:
                                self.fault = "LOCOMOTION_FAILED: " + str(error)
                                self.control_failure_context = {"sim_dt_s": stamp - previous, "joint_age_s": age,
                                                                "maximum_step_s": self.config["maximum_step_s"],
                                                                "wall_unix_ns": time.time_ns()}
                                self.authority.revoke(self.fault)
                            rospy.logerr(self.fault)
                        previous = stamp
                    elif stamp < previous:
                        with self.lock:
                            self.fault = "SIMULATION_CLOCK_RESET: restart required"
                            self.authority.revoke(self.fault)
                time.sleep(max(0, self.config["control_period_s"] - (time.monotonic() - cycle)))
        finally:
            self.halt()
            self.server.stop()
            if self.backend and hasattr(self.backend, "close"):
                self.backend.close()
            for solver in solvers.values():
                solver.close()


def main():
    config = json.loads(Path(sys.argv[1]).read_text())
    # ROS's time-zero initialization otherwise blocks while Gazebo is paused.
    rospy.init_node("puppypi_sim_bridge", disable_rostime=True)
    SimulationBridge(config).run()


if __name__ == "__main__":
    main()
