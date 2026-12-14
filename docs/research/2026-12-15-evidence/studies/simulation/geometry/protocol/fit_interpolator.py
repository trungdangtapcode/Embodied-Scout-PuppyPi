"""Uninstalled PCHIP calibration diagnostic using original scipy implementation."""
import json,hashlib,inspect
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
R=Path(__file__).parent
# Original component invariant example, before the adapter calibration.
example_x=np.array([0.,1.,2.,3.]);example_y=np.array([0.,1.,1.5,1.8]);example=PchipInterpolator(example_x,example_y,extrapolate=False)
assert np.allclose(example(example_x),example_y)
d=json.loads((R/'angle-comparison.json').read_text())
sdk=json.loads((R/'dense-sdk-v5/results.json').read_text())
training=[]
for i,row in enumerate(d['grid']):
 if sdk['grid'][i]['split']=='fit':training.append((row['legs'][0]['sdk_servo_knee_rad'],row['legs'][0]['reference_knee_rad']))
training.sort();unique=[]
for x,y in training:
 if unique and x==unique[-1][0]:
  if abs(y-unique[-1][1])>1e-10:raise RuntimeError('Conflicting same servo-angle references')
 else:unique.append((x,y))
x,y=np.array(unique).T
if np.any(np.diff(y)>1e-10):raise RuntimeError('Nonmonotone calibration')
interpolator=PchipInterpolator(x,y,extrapolate=False)
rows=[]
for i,row in enumerate(d['grid']):
 k=row['legs'][0]['sdk_servo_knee_rad'];q=float(interpolator(k))
 if not np.isfinite(q):raise RuntimeError('Out of calibration domain; no extrapolation')
 rows.append({'index':i,'split':sdk['grid'][i]['split'],'sdk_servo_knee_rad':k,'mapped_knee_rad':q,'reference_knee_rad':row['legs'][0]['reference_knee_rad'],'error_rad':q-row['legs'][0]['reference_knee_rad']})
result={'method':'actual scipy.interpolate.PchipInterpolator; project calibration, not manufacturer mapping or physical measurements','training_pose_count':len(training),'unique_knots':len(unique),'knots':unique,'rows':rows,'runtime_source_sha256':hashlib.sha256(Path(inspect.getsourcefile(PchipInterpolator)).read_bytes()).hexdigest(),'production_applied':False}
(R/'pchip-diagnostic.json').write_text(json.dumps(result,indent=2))
a=np.array([r['error_rad'] for r in rows if r['split']=='validation']);print('knots',len(unique),'heldout_max_deg',np.degrees(abs(a).max()),'heldout_rms_deg',np.degrees(np.sqrt(np.mean(a*a))))
