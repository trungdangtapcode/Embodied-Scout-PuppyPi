import sys, json
for l in sys.stdin:
    if l.startswith('{'):
        e = json.loads(l); n = e['net_after_stop']; de = (e.get('drive_error') or {}).get('error', '')
        print('%-16s fwd %7.1f left %6.1f yaw %7.1f %s %s' % (e['label'], n['forward_cm'], n['left_cm'], n['yaw_deg'], e['fault'] or '', de), flush=True)
    elif 'CASE' in l or 'CLEANUP' in l or 'Error' in l or 'DRIVE_ERROR' in l:
        print(l.rstrip()[-160:], flush=True)
