"""Read public manifests and bounded safetensors headers; never run model code."""
import concurrent.futures
import datetime
import hashlib
import json
import math
from pathlib import Path
import struct
import urllib.error
import urllib.request

OUT = Path(__file__).resolve().parent
MODELS = {
    'lightnav': 'LightOriginsHQ/LightNav-0',
    'minicpm': 'openbmb/MiniCPM-RobotTrack',
    'vlx': 'omlab/VLX-Go-1.0',
    'omtrack': 'omlab/OmTrackVLA-0.6B',
    'refertrack': 'hjyeee/ReferTrack-Qwen3-4B',
    'oa-vat': 'Harry2222/follow-dp-unrealcv',
    'dinov3': 'facebook/dinov3-vits16-pretrain-lvd1689m',
    'siglip': 'google/siglip-so400m-patch14-384',
    'qwen3': 'Qwen/Qwen3-4B',
}

def fetch(url, path, headers=None, limit=8 * 1024 * 1024):
    receipt = {'url': url, 'checked_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=25) as response:
            data = response.read(limit + 1)
            receipt.update(status=response.status, content_range=response.headers.get('Content-Range'))
        if len(data) > limit:
            raise ValueError('Response exceeded acquisition byte limit')
        path.write_bytes(data)
        receipt.update(path=str(path.relative_to(Path.cwd())), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        return receipt, data
    except Exception as exc:
        receipt.update(error=str(exc), status=getattr(exc, 'code', receipt.get('status')))
        return receipt, None

def inspect(item):
    name, repo = item
    receipt, data = fetch(f'https://huggingface.co/api/models/{repo}?blobs=true', OUT / f'{name}-manifest.json')
    result = {'name': name, 'repo': repo, 'receipts': [receipt]}
    if data is None:
        return result
    model = json.loads(data)
    revision = model['sha']
    result.update(revision=revision, gated=model.get('gated'), license=model.get('cardData', {}).get('license'), safetensors=model.get('safetensors'))
    files = model.get('siblings', [])
    result['tensor_files'] = [{k: f.get(k) for k in ('rfilename', 'size', 'lfs')} for f in files if f['rfilename'].endswith(('.pt', '.pth', '.ckpt', '.bin', '.safetensors'))]
    result['single_safetensors_bytes'] = sum(f.get('size', 0) for f in files if f['rfilename'].endswith('.safetensors'))
    for filename in ('config.json', 'README.md', 'model_config.json', 'preprocessor_config.json'):
        if any(f['rfilename'] == filename for f in files):
            r, _ = fetch(f'https://huggingface.co/{repo}/resolve/{revision}/{filename}', OUT / f'{name}-{filename}')
            result['receipts'].append(r)
    if any(f['rfilename'] == 'model.safetensors' for f in files):
        # One range only; reject an ignored Range instead of reading a full tensor.
        url = f'https://huggingface.co/{repo}/resolve/{revision}/model.safetensors'
        r = {'url': url, 'checked_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'scope': 'Header only; no tensor payload retained, no full-file digest verification'}
        try:
            req = urllib.request.Request(url, headers={'Range': 'bytes=0-2097151'})
            with urllib.request.urlopen(req, timeout=25) as response:
                r.update(status=response.status, content_range=response.headers.get('Content-Range'))
                if response.status != 206 or not (response.headers.get('Content-Range') or '').startswith('bytes 0-'):
                    raise ValueError('Range request not honored; no full tensor read')
                prefix = response.read(8)
                length = struct.unpack('<Q', prefix)[0]
                if length < 2 or length > 2 * 1024 * 1024 - 8:
                    raise ValueError(f'Invalid or out-of-budget header length: {length}')
                raw = response.read(length)
                if len(raw) != length:
                    raise ValueError('Truncated safetensors header')
            header = json.loads(raw)
            path = OUT / f'{name}-safetensors-header.json'
            path.write_bytes(raw)
            grouped = {}
            for key, tensor in header.items():
                if key == '__metadata__':
                    continue
                n = math.prod(tensor['shape'])
                entry = grouped.setdefault(tensor['dtype'], {'elements': 0, 'payload_bytes': 0})
                entry['elements'] += n
                entry['payload_bytes'] += tensor['data_offsets'][1] - tensor['data_offsets'][0]
            r.update(path=str(path.relative_to(Path.cwd())), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), tensors=len(header) - ('__metadata__' in header), stored_elements=sum(x['elements'] for x in grouped.values()), by_dtype=grouped)
        except Exception as exc:
            r.update(error=str(exc), status=getattr(exc, 'code', r.get('status')))
        result['header_probe'] = r
    (OUT / f'{name}-receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    return result

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(inspect, MODELS.items()))
(OUT / 'collection.json').write_text(json.dumps(results, indent=2) + '\n')
for r in results:
    print(json.dumps({k: r.get(k) for k in ('name', 'revision', 'gated', 'license', 'safetensors', 'single_safetensors_bytes')}), flush=True)
