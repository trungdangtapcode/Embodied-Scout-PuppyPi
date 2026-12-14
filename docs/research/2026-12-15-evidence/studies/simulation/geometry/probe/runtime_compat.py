"""Original native SciPy runtime compatibility only; no app integration claim."""
import json,time,hashlib,inspect
from pathlib import Path
import numpy as np
import scipy
from scipy.interpolate import PchipInterpolator
r=Path('/out');data=json.loads((r/'pchip-diagnostic.json').read_text());knots=np.array(data['knots'])
curve=PchipInterpolator(knots[:,0],knots[:,1],extrapolate=False)
x=np.array([row['sdk_servo_knee_rad'] for row in data['rows']]);expected=np.array([row['mapped_knee_rad'] for row in data['rows']]);actual=curve(x)
samples=[];probe=np.array([-.7,.2,.8,1.2]);curve(probe)
for i in range(2000):
 start=time.perf_counter();curve(probe);samples.append(time.perf_counter()-start)
result={'scipy':scipy.__version__,'numpy':np.__version__,'paired_points':len(x),'max_absolute_difference_rad':float(np.max(abs(actual-expected))),
 'four_knee_evaluation_us':{'p50':float(np.percentile(samples,50)*1e6),'p95':float(np.percentile(samples,95)*1e6),'max':float(max(samples)*1e6)},
 'runtime_source_sha256':hashlib.sha256(Path(inspect.getsourcefile(PchipInterpolator)).read_bytes()).hexdigest(),
 'scope':'isolated native PCHIP evaluation; excludes SDK RPC, ROS, physics, transport and actual physical quality'}
(r/'native-runtime-compat.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2),flush=True)
