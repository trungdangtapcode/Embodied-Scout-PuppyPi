"""Read or lower the physics rate inside a disposable Gazebo container."""

import json
import sys

import rospy
from gazebo_msgs.srv import GetPhysicsProperties, SetPhysicsProperties

read_physics = rospy.ServiceProxy("/gazebo/get_physics_properties", GetPhysicsProperties)
before = read_physics()
if not before.success:
    raise RuntimeError(before.status_message)
if sys.argv[1]:
    rate = float(sys.argv[1])
    if not 0 < rate < before.max_update_rate or before.pause:
        raise ValueError("The probe requires a running simulator and a lower, positive rate.")
    set_physics = rospy.ServiceProxy("/gazebo/set_physics_properties", SetPhysicsProperties)
    changed = set_physics(before.time_step, rate, before.gravity, before.ode_config)
    if not changed.success:
        raise RuntimeError(changed.status_message)
after = read_physics()
if not after.success:
    raise RuntimeError(after.status_message)
print(json.dumps({"step_s": after.time_step, "rate_hz": after.max_update_rate, "paused": after.pause}))
