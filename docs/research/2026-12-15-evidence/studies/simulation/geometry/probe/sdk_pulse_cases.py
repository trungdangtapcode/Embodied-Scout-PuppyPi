"""Actual SDK original static send/force/wait sequence into original board policy."""
import hashlib,json,time
from pathlib import Path
import numpy as np
import HiwonderPuppy as sdk
from vendor_servo_policy import ServoPulsePolicy
args=json.loads(Path('/out/inputs.json').read_text());policy=None
# Match the original source callback signature; no hardware transport is imported.
def sink(id,pulse,use_time):policy.receive(id,pulse,use_time)
p=sdk.HiwonderPuppy(setServoPulse=sink,servoParams=sdk.PWMServoParams(),dof='8');p.imu=None
policy=ServoPulsePolicy(p.servo_params,args['limits'],Path('/board-source/pwm_servo_control.py'),args['board_sha256'])
rows=[]
for x,z in ((-.5,-10),(0,-5.5),(0,-5.6),(0,-5.8),(0,-5),(-4,-5),(4,-5),(-4,-14),(4,-14),(-.5,-10)):
 coords=np.array([[x]*4,[0.]*4,[z]*4]);angles=p.fourLegsRelativeCoordControl(coords/100)
 p.servo_force_run();p.sendServoAngle(angles,time=100)
 # The original example remains alive after sending. Preserve completion time.
 time.sleep(.3)
 accepted,receipt=policy.read()
 rows.append({'coords_cm':coords.tolist(),'sdk_servo_rad':angles.tolist(),'accepted_servo_rad':accepted,'actual_original_board':receipt})
 Path('/out/pulse-cases.json').write_text(json.dumps(rows,indent=2))
print(json.dumps({'cases':len(rows),'source':'actual original SDK virtual pulses through original board policy'}),flush=True)
