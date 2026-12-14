"""Read the original motion callbacks with synthetic joystick IO only.
No control, ROS or hardware access. Model predictions are genuine recordings.
"""
import ast
from types import SimpleNamespace
from functools import partial
import threading,os,sys,time,math,hashlib
from pathlib import Path
import numpy as np
path=Path('.upstream/puppypi-kit-ros1-20261112/src/puppy_control/scripts/remote_control_joystick.py')
assert hashlib.sha256(path.read_bytes()).hexdigest()=='84d4ca50b7ecbd00f6278b9c20a30aea0ff4cd20152c0841b8bdbcae1e11a333'
def fail(e):raise e
def silent(*args): pass
def readkit():
    # All assignments, function and class definitions. No ROS node / hardware initialization.
    mod=ast.parse(path.read_text())
    mod.body=[k for k in mod.body if isinstance(k,(ast.Assign,ast.FunctionDef,ast.ClassDef))]
    ns=dict(np=np,os=os,math=math,partial=partial,threading=threading,
            pg=SimpleNamespace(event=SimpleNamespace(pump=silent)),
            rospy=SimpleNamespace(logerr=fail,loginfo=silent,logdebug=silent))
    exec(compile(mod,str(path),'exec'),ns)
    return ns
ns=readkit()
def original_joystick(fwd,turn):
    J=ns['Joystick']; j=J.__new__(J)
    ns['js']=j; j.lock=threading.Lock()
    j.BUTTONS_NEW=ns['BUTTONS']
    j.PRESSED_ACTION_MAP=ns['PRESSED_ACTION_MAP_BUTTONS']
    j.RELEASED_ACTION_MAP=ns['RELEASED_ACTION_MAP_BUTTONS']
    j.HOLD_ACTION_MAP=ns['HOLD_ACTION_MAP_BUTTONS']
    j.last_buttons=np.zeros(len(j.BUTTONS_NEW),dtype=int)
    j.hold_count=[0]*len(j.BUTTONS_NEW)
    axes=[-turn,-fwd,0.,0.]
    j.js=SimpleNamespace(get_hat=lambda i:(0.,0.), get_button=lambda i:0,get_axis=lambda i:axes[i])
    values=[]
    ns['PuppyVelocityPub']=SimpleNamespace(publish=lambda **kw:values.append(kw))
    j.update_buttons()
    applied=dict(ns['PuppyMove'])
    axes[:]=[0.,0.,0.,0.]
    j.update_buttons()
    assert not any(ns['PuppyMove'].values())
    return float(applied['x']),float(applied['yaw_rate']),values
if __name__=='__main__':
    for v in [(0.803,0.394),(1,1),(-1,-1),(.5,.5),(-.5,-.5),(.501,-.501)]:
        print(v,original_joystick(*v))
