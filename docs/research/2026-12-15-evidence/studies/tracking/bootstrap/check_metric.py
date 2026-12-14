import importlib.util,json
from pathlib import Path
import numpy as np
from PIL import Image
p=Path('runs/interactive-tracking-research-2026-11-02/davis-evaluation/davis2017/metrics.py')
s=importlib.util.spec_from_file_location('original_davis_metrics',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
r=Path('runs/tracking-bootstrap-audit-2026-11-03');d=json.loads((r/'probe.json').read_text());checks=[]
for c in d['comparisons']:
 i=c['index'];a=np.asarray(Image.open(r/f'dense-{i}.png'))>0;b=np.asarray(Image.open(r/f'jump-{i}.png'))>0
 v=float(m.db_eval_iou(a,b));assert abs(v-c['agreement_iou_not_accuracy'])<1e-12
 checks.append({'index':i,'original_davis_db_eval_iou':v})
(r/'original-metric-check.json').write_text(json.dumps({'scope':'Model-versus-model agreement, not benchmark GT accuracy','source':str(p),'checks':checks},indent=2))
print(checks)
