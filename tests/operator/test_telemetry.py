"""Real framework/persistence lifecycle tests on isolated synthetic input."""

from dataclasses import replace
import io
import json
import threading
import time

import pytest
from fastapi.testclient import TestClient
from mcap.reader import make_reader

from teach_and_find.config import Settings
from teach_and_find.errors import AssistantError
from teach_and_find.mobile.api import create_app
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.telemetry.collectors import ProcessSampler, worker_snapshot
from teach_and_find.telemetry.service import Telemetry
from teach_and_find.telemetry.store import TelemetryStore
from teach_and_find.telemetry.mcap import export_mcap, import_mcap
from teach_and_find.storage import EvidenceStore


def settings(tmp_path, **values):
    cfg = Settings()
    return replace(cfg, assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
                   telemetry=replace(cfg.telemetry, **values))


def await_value(check):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(.02)
    raise AssertionError("Condition did not become true")


def test_admin_archive_rotation_preserves_history_and_live_identity(tmp_path):
    cfg = settings(tmp_path, max_bytes=32 * 1024, period_s=.02)
    service = Telemetry(cfg, OperatorRuntime(cfg))
    archive = service.store
    old_id = archive.create({"schema_version": 1})
    jpeg = b"\xff\xd8" + b"z" * (31 * 1024)
    archive.append(old_id, [{
        "kind": "host", "payload": {}, "received_ns": time.time_ns(),
        "frame_id": "fixture:1", "jpeg": jpeg,
    }])
    archive.finish(old_id, "failed", "quota fixture", 1)
    service.start()
    try:
        assert service.management()["action"] == "retain"
        identity = service.live_session_id
        service.manage_archive("retain")
        assert service.accepting and service.live_session_id == identity
        assert archive.detail(old_id)["status"] == "failed"
        assert archive.image(old_id, "fixture:1") == jpeg
        assert archive.page(old_id)["records"][0]["frame_id"] == "fixture:1"
        with pytest.raises(AssistantError, match="read-only"):
            archive.delete(old_id)
        service.manage_archive("stop")
        assert service.management()["action"] == "start"
        service.manage_archive("start")
        assert service.live_session_id == identity
        with pytest.raises(AssistantError, match="already in use"):
            archive.retain_archive()
    finally:
        service.close()
    assert TelemetryStore(tmp_path, cfg.telemetry).image(old_id, "fixture:1") == jpeg


def test_real_app_records_original_image_and_mcap_without_authority(tmp_path):
    app = create_app(settings(tmp_path))
    with TestClient(app) as client:
        assert client.get('/api/telemetry').status_code == 401
        client.post('/api/session', json={'token': app.state.sessions.token}).raise_for_status()
        service = app.state.telemetry
        await_value(lambda: service.last and service.last['camera'])
        app.state.runtime.event('test_event', 'explicit synthetic acceptance event')
        rows = await_value(lambda: [r for r in service.store.page(service.ident)['records'] if r['kind']=='event'])
        event = rows[0]
        image = client.get(f'/api/telemetry/sessions/{service.ident}/image', params={'frame_id':event['frame_id']})
        assert image.status_code == 200 and image.content.startswith(b'\xff\xd8')
        # Retention belongs to telemetry, not Replay or the short camera mailbox.
        await_value(lambda: client.get('/api/frame.jpg', params={'id': event['frame_id']}).status_code == 409)
        assert service.store.image(service.ident,event['frame_id']) == image.content
        exported = client.get(f'/api/telemetry/sessions/{service.ident}/export').content
        original = list(make_reader(io.BytesIO(exported)).iter_messages(log_time_order=False))
        assert any(json.loads(m.data).get('type') == 'record' for _,_,m in original)
        imported = client.post('/api/telemetry/import',content=exported)
        assert imported.status_code == 201, imported.text
        imported_id = imported.json()['id']
        assert service.store.image(imported_id,event['frame_id']) == image.content
        assert service.store.detail(imported_id)['origin']=='imported'
        assert app.state.runtime.gate.owner is None
        assert client.delete(f'/api/telemetry/sessions/{service.ident}').status_code >= 400
    assert all(not thread.is_alive() for thread in service.threads)
    assert service.store.detail(service.ident)['status']=='completed'
    again = TelemetryStore(tmp_path, settings(tmp_path).telemetry)
    assert again.detail(imported_id)['status']=='imported'
    again.delete(imported_id)
    with pytest.raises(AssistantError):
        again.image(imported_id,event['frame_id'])


def test_restart_marks_interruption_and_unknown_database_fails(tmp_path):
    cfg = settings(tmp_path)
    store = TelemetryStore(tmp_path,cfg.telemetry)
    ident = store.create({'schema_version':1})
    store.recover()
    assert store.detail(ident)['status']=='interrupted'
    with store.db() as db:
        db.execute('PRAGMA user_version=99')
    with pytest.raises(AssistantError,match='newer app'):
        TelemetryStore(tmp_path,cfg.telemetry)


def test_quota_atomicity_page_boundaries_and_original_extrema(tmp_path):
    cfg=settings(tmp_path,max_bytes=1500)
    store=TelemetryStore(tmp_path,cfg.telemetry)
    ident=store.create({'schema_version':1})
    rows=[{'received_ns':time.time_ns()+i,'kind':'client','payload':{'display_fps':v}} for i,v in enumerate([1,1000,2])]
    store.append(ident,rows)
    first=store.page(ident,limit=2)
    assert first['has_more'] and [r['payload']['display_fps'] for r in first['records']]==[1,1000]
    assert store.page(ident,after=first['next_after'])['records'][0]['payload']['display_fps']==2
    with pytest.raises(AssistantError):
        store.append(ident,rows*10)
    assert len(store.page(ident)['records'])==3
    with pytest.raises(AssistantError):
        store.page(ident,limit=1001)
    with pytest.raises(AssistantError):
        store.page(ident,start_ns=1,end_ns=3601*10**9)


def test_overload_and_slow_writer_do_not_wait_on_control(tmp_path):
    cfg=settings(tmp_path,queue_capacity=2)
    runtime=OperatorRuntime(cfg)
    service=Telemetry(cfg,runtime)
    service.accepting=True
    started=time.monotonic()
    for index in range(1000):
        service.offer('event',{'index':index})
    assert time.monotonic()-started < .3
    assert service.pending.qsize()==2 and service.dropped==998
    runtime.telemetry_sink=service.offer
    runtime.stop('explicit_test_stop')
    assert runtime.gate.owner is None
    assert service.pending_bytes <= cfg.telemetry.queue_max_bytes


def test_slow_storage_failure_does_not_block_stop_or_claim_complete(tmp_path,monkeypatch):
    cfg=settings(tmp_path,queue_capacity=2)
    runtime=OperatorRuntime(cfg)
    service=Telemetry(cfg,runtime)
    entered,release=threading.Event(),threading.Event()
    def blocked_write(*args, **kwargs):
        entered.set()
        assert release.wait(3)
        raise OSError('injected full disk')
    monkeypatch.setattr(service.store,'append',blocked_write)
    service.start()
    runtime.telemetry_sink=service.offer
    assert entered.wait(2)
    started=time.monotonic()
    runtime.stop('operator_stop')
    assert time.monotonic()-started < .1
    release.set()
    await_value(lambda: service.failure)
    service.close()
    assert 'injected full disk' in service.failure
    assert service.overview()['active_id'] is None
    assert service.store.detail(service.ident)['status']=='failed'
    assert runtime.gate.owner is None


def test_lock_deadline_is_explicit_gap(tmp_path):
    cfg=settings(tmp_path)
    runtime=OperatorRuntime(cfg)
    service=Telemetry(cfg,runtime)
    service.accepting=True
    held,release=threading.Event(),threading.Event()
    def holder():
        with runtime.lock:
            held.set(); release.wait(2)
    thread=threading.Thread(target=holder)
    thread.start(); assert held.wait(1)
    try:
        started=time.monotonic()
        assert service.snapshot() is None
        assert time.monotonic()-started < .1
        assert service.dropped==1
        assert service.pending.get_nowait()['kind']=='gap'
    finally:
        release.set();thread.join()


def test_mcap_corrupt_compressed_and_size_fail_without_imported_session(tmp_path):
    from mcap.writer import Writer
    cfg=settings(tmp_path)
    store=TelemetryStore(tmp_path,cfg.telemetry)
    stream=io.BytesIO();writer=Writer(stream);writer.start(profile='scout.telemetry.v1')
    channel=writer.register_channel(topic='scout.telemetry.v1',message_encoding='json',schema_id=0)
    writer.add_message(channel,time.time_ns(),b'{}',time.time_ns());writer.finish()
    for data in [b'bad',stream.getvalue(),b'\x89MCAP0\r\n\x06'+b'\xff'*8+b'\x89MCAP0\r\n']:
        with pytest.raises(AssistantError):import_mcap(store,data)
    assert store.sessions()==[]


@pytest.mark.parametrize('framework',['psutil','mcap'])
def test_missing_required_framework_is_visible_while_stop_remains(tmp_path,monkeypatch,framework):
    import teach_and_find.telemetry.service as module
    import sys
    def missing(*args):raise ImportError('required psutil unavailable')
    if framework=='psutil':
        monkeypatch.setattr(module,'ProcessSampler',missing)
    else:
        monkeypatch.setitem(sys.modules,'mcap.writer',None)
    app=create_app(settings(tmp_path))
    with TestClient(app) as client:
        client.post('/api/session',json={'token':app.state.sessions.token})
        assert client.get('/api/telemetry').status_code==503
        assert framework in client.get('/api/telemetry').text
        assert client.post('/api/stop').status_code==200


def test_original_psutil_and_existing_worker_clock_formats(tmp_path):
    sampler=ProcessSampler(2)
    first=sampler.sample()
    assert first['processes'][0]['cpu_percent'] is None
    assert first['processes'][0]['rss_bytes']>0
    time.sleep(.02)
    assert sampler.sample()['processes'][0]['cpu_percent'] is not None
    with EvidenceStore(tmp_path) as store:
        store.db.execute("INSERT INTO memory_worker VALUES(1,'test',1,?,'ready',NULL)", ('2026-11-04T12:00:00+00:00',))
        store.db.execute("INSERT INTO tracking_worker VALUES(1,1,?,'ready',NULL)",(time.time(),))
        store.db.commit()
    workers=worker_snapshot(tmp_path)
    assert len(workers)==2 and all(w['heartbeat_age_s']>=0 for w in workers)


def test_live_tail_skips_backlog_but_history_retains_every_record(tmp_path):
    cfg=settings(tmp_path)
    store=TelemetryStore(tmp_path,cfg.telemetry)
    ident=store.create({'schema_version':1})
    store.append(ident,[{'kind':'client','received_ns':time.time_ns()+i,'payload':{'display_fps':i}}
                        for i in range(1200)])
    live=store.tail(ident,limit=100)
    assert live['skipped_in_live_view']==1100
    assert live['records'][0]['ordinal']==1100 and live['records'][-1]['ordinal']==1199
    assert store.page(ident,limit=1)['records'][0]['ordinal']==0
    assert store.tail(ident,after=1199,limit=100)['records']==[]


def test_real_mcap_import_larger_than_general_upload_gate(tmp_path):
    app=create_app(settings(tmp_path))
    with TestClient(app) as client:
        client.post('/api/session',json={'token':app.state.sessions.token})
        store=app.state.telemetry.store
        ident=store.create({'schema_version':1,'method':'explicit transport-only large JSON fixture'},status='imported',origin='test')
        store.append(ident,[{'kind':'event','received_ns':time.time_ns()+i,'payload':{'text':'x'*200000}} for i in range(35)])
        exported=export_mcap(store,ident)
        assert 6*1024*1024 < len(exported) < 16*1024*1024
        result=client.post('/api/telemetry/import',content=exported)
        assert result.status_code==201,result.text
        assert result.json()['records']==35
        assert app.state.runtime.gate.owner is None
    assert store.detail(app.state.telemetry.ident)['status']=='completed'


def test_resource_error_retains_camera_samples_and_persistent_gap(tmp_path,monkeypatch):
    cfg=settings(tmp_path,resource_period_s=.05,period_s=.02)
    runtime=OperatorRuntime(cfg)
    service=Telemetry(cfg,runtime)
    def missing():raise OSError('injected process permission failure')
    monkeypatch.setattr(service.sampler,'sample',missing)
    service.start()
    await_value(lambda:service.last)
    await_value(lambda:service.store.detail(service.ident)['dropped']>0)
    service.close()
    detail=service.store.detail(service.ident)
    assert detail['status']=='incomplete'
    records=service.store.page(service.ident)['records']
    assert any(r['kind']=='host' for r in records)
    assert any(r['kind']=='gap' for r in records)
    assert 'permission failure' in service.failure


def test_import_cannot_replace_pixels_under_an_existing_frame_id(tmp_path):
    import hashlib
    from mcap.writer import Writer
    store=TelemetryStore(tmp_path,settings(tmp_path).telemetry)
    stream=io.BytesIO();writer=Writer(stream,use_chunking=False);writer.start(profile='scout.telemetry.v1')
    channel=writer.register_channel(topic='scout.telemetry.v1',message_encoding='json',schema_id=0)
    writer.add_message(channel,time.time_ns(),json.dumps({'type':'manifest','session':{}}).encode(),time.time_ns())
    import base64
    for value in (b'\xff\xd8explicit-test-a',b'\xff\xd8explicit-test-b'):
        digest=hashlib.sha256(value).hexdigest()
        item={'type':'record','record':{'kind':'event','received_ns':time.time_ns(),'payload':{'kind':'fixture'},'frame_id':'fixture:1','sha256':digest},
              'frame':{'id':'fixture:1','sha256':digest,'jpeg_base64':base64.b64encode(value).decode()}}
        writer.add_message(channel,time.time_ns(),json.dumps(item).encode(),time.time_ns())
    writer.finish()
    with pytest.raises(AssistantError,match='Conflicting original pixels'):
        import_mcap(store,stream.getvalue())
    assert store.sessions()==[]


def test_live_continues_after_quota_and_does_not_read_archive(tmp_path, monkeypatch):
    app = create_app(settings(tmp_path, max_bytes=3000))
    with TestClient(app) as client:
        assert client.get('/api/telemetry/live').status_code == 401
        client.post('/api/session', json={'token': app.state.sessions.token}).raise_for_status()
        service = app.state.telemetry
        await_value(lambda: service.failure)
        first = await_value(lambda: (p if (p := client.get('/api/telemetry/live').json())['current'] else None))
        assert first['error'] and not first['recording']
        def broken(*args, **kwargs):
            raise AssertionError('Live must not read any archive method')
        for name in ['sessions', 'page', 'tail', 'detail', 'image']:
            monkeypatch.setattr(service.store, name, broken)
        runtime = app.state.runtime
        runtime.event('after_archive_failed', 'Explicit synthetic diagnostic event')
        second = await_value(lambda: (p if (p := client.get('/api/telemetry/live').json())['next_after'] > first['next_after'] else None))
        assert second['current']['received_ns'] >= first['current']['received_ns']
        await_value(lambda: any(r['payload'].get('kind') == 'after_archive_failed' for r in client.get('/api/telemetry/live').json()['records']))
        runtime.stop('operator_stop')
        assert runtime.gate.owner is None
        assert second['ring_bytes'] <= service.cfg.live_max_bytes


def test_live_ring_byte_bound_slow_viewer_and_independent_admission(tmp_path):
    from teach_and_find.telemetry.live import LiveTelemetry
    cfg = settings(tmp_path, live_capacity=3, live_max_bytes=1200, live_pending_capacity=2).telemetry
    live = LiveTelemetry(cfg)
    for i in range(30):
        live.offer('client', {'sequence': i, 'text': 'x' * 100}, None)
        live.collect()
    page = live.page(after=1, limit=2)
    assert len(page['records']) == 2
    assert page['skipped_in_live_view'] > 0 and page['ring_replaced'] > 0
    assert page['ring_bytes'] <= 1200
    for _ in range(10): live.offer('client', {'value': 1}, None)
    assert live.pending.qsize() == 2 and live.dropped == 8
    live.collect()
    returned = live.page(-1, 2)
    returned['records'][0]['payload']['value'] = 'changed externally'
    assert live.page(-1, 2)['records'][0]['payload']['value'] == 1



def test_live_restart_epoch_discards_old_viewer_cursor(tmp_path):
    from teach_and_find.telemetry.live import LiveTelemetry
    cfg = settings(tmp_path).telemetry
    old, restarted = LiveTelemetry(cfg), LiveTelemetry(cfg)
    restarted.offer('host', {'actual_test_input': 1}, None)
    restarted.collect()
    page = restarted.page(100_000, 500, old.stream_id)
    assert page['stream_id'] != old.stream_id
    assert page['records'][0]['ordinal'] == 1
    assert page['skipped_in_live_view'] == 0


def test_live_rejects_oversize_nonprimitive_and_cyclic_metadata_before_admission(tmp_path):
    from teach_and_find.telemetry.live import LiveTelemetry
    live = LiveTelemetry(settings(tmp_path).telemetry)
    cycle = {}; cycle['self'] = cycle
    for value in [{'data': 'x' * 300_000}, {'image': b'JPEG'}, cycle, {'nodes': list(range(3000))}]:
        live.offer('event', value, None)
    assert live.pending.empty() and live.dropped == 4
    live.offer('client', {'display_fps': 4.1, 'rejected': False, 'timing': None}, None)
    live.collect()
    assert live.page(-1, 10)['records'][0]['payload']['display_fps'] == 4.1
