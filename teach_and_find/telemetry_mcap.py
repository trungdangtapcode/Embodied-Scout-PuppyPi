"""Original MCAP SDK interchange, with a bounded unchunked application profile."""

import base64
import io
import json
import struct
import time
import math

from teach_and_find.errors import AssistantError
from teach_and_find.telemetry_store import encode


PROFILE = "scout.telemetry.v1"
MAGIC = b"\x89MCAP0\r\n"


def validate_payload(kind, payload):
    """Validate presentation-critical fields, never trust an imported live-looking value."""
    def number(value):
        return value is None or (type(value) in (int, float) and math.isfinite(value))
    if kind == "client":
        for key in ("display_fps", "input_to_adapter_reply_ms", "input_to_host_reply_ms", "image_age_bound_ms"):
            if not number(payload.get(key)):
                raise ValueError(f"Invalid numeric client field: {key}")
    if kind == "host":
        camera, control = payload.get("camera"), payload.get("control")
        if camera is not None and (not isinstance(camera, dict) or not number(camera.get("age_s"))):
            raise ValueError("Invalid camera sample")
        if not isinstance(control, dict):
            raise ValueError("Invalid control sample")
        trace = control.get("trace")
        if trace is not None and (not isinstance(trace, dict) or not number(trace.get("host_to_adapter_ack_ms"))):
            raise ValueError("Invalid diagnostic trace")
    if kind == "resources":
        processes, workers = payload.get("processes", []), payload.get("workers", [])
        if not isinstance(processes, list) or len(processes) > 16 or not isinstance(workers, list) or len(workers) > 5:
            raise ValueError("Invalid process/worker collection")
        for process in processes:
            if not isinstance(process, dict) or not all(number(process.get(key)) for key in ("pid", "cpu_percent", "rss_bytes", "threads")):
                raise ValueError("Invalid process sample")
            if not all(isinstance(process.get(key, ""), str) for key in ("role", "name", "status")):
                raise ValueError("Invalid process label")
        for worker in workers:
            if (not isinstance(worker, dict) or worker.get("heartbeat_age_s") is None or
                    not number(worker.get("heartbeat_age_s")) or
                    not all(isinstance(worker.get(k, ""), str) for k in ("worker", "status"))):
                raise ValueError("Invalid worker sample")
    for key in ("kind", "message", "reason", "error", "error_code"):
        if key in payload and payload[key] is not None and not isinstance(payload[key], str):
            raise ValueError(f"Invalid event text: {key}")


class LimitedBytes(io.BytesIO):
    def __init__(self, maximum):
        super().__init__()
        self.maximum = maximum

    def write(self, data):
        if self.tell() + len(data) > self.maximum:
            raise AssistantError("TELEMETRY_EXPORT_LIMIT", "Export exceeds 16 MiB; choose a smaller range.")
        return super().write(data)


def export_mcap(store, ident, after=-1, limit=1000):
    from mcap.writer import Writer, CompressionType
    cfg = store.cfg
    if not 1 <= limit <= cfg.max_export_records:
        raise AssistantError("TELEMETRY_EXPORT_LIMIT", "Invalid export record limit.")
    session = store.detail(ident)
    stream = LimitedBytes(cfg.max_export_bytes)
    writer = Writer(stream, use_chunking=False, compression=CompressionType.NONE)
    writer.start(profile=PROFILE)
    channel = writer.register_channel(topic=PROFILE, message_encoding="json", schema_id=0)
    now = time.time_ns()
    writer.add_message(channel, log_time=now, publish_time=now, data=encode({
        "type": "manifest", "session": session, "selection": {"after": after, "limit": limit},
        "time_basis": "host receipt; unknown source publish time equals log time per MCAP specification",
    }).encode())
    count, frames = 0, set()
    while count < limit:
        page = store.page(ident, after, min(1000, limit-count))
        for record in page["records"]:
            frame = None
            if record["sha256"] and record["frame_id"] not in frames:
                jpeg = store.image(ident, record["frame_id"])
                frame = {"id": record["frame_id"], "sha256": record["sha256"],
                         "jpeg_base64": base64.b64encode(jpeg).decode()}
                frames.add(record["frame_id"])
            writer.add_message(channel, log_time=record["received_ns"], publish_time=record["received_ns"],
                               data=encode({"type": "record", "record": record, "frame": frame}).encode())
            count += 1
        after = page["next_after"]
        if not page["has_more"] or not page["records"]:
            break
    writer.finish()
    return stream.getvalue()


def import_mcap(store, data):
    """Reject compressed/oversize records before SDK decoding; never replay actions."""
    from mcap.reader import NonSeekingReader
    from mcap.exceptions import McapError
    import hashlib
    cfg = store.cfg
    if len(data) > cfg.max_export_bytes or not data.startswith(MAGIC) or not data.endswith(MAGIC):
        raise AssistantError("TELEMETRY_IMPORT_FORMAT", "Expected a bounded Scout MCAP file.")
    offset, record_count = 8, 0
    while offset < len(data)-8:
        if offset + 9 > len(data)-8:
            raise AssistantError("TELEMETRY_IMPORT_FORMAT", "Truncated MCAP record.")
        opcode, length = struct.unpack_from("<BQ", data, offset)
        # Opcode 6 is Chunk. No decompression of user input in this profile.
        if opcode == 6 or length > 2 * cfg.max_image_bytes or offset + 9 + length > len(data)-8:
            raise AssistantError("TELEMETRY_IMPORT_FORMAT", "Compressed, oversized or truncated MCAP record.")
        offset += 9 + length
        record_count += 1
        if record_count > cfg.max_export_records + 32:
            raise AssistantError("TELEMETRY_IMPORT_LIMIT", "Too many MCAP records.")
    manifest, items, frames, expected_frames = None, [], {}, []
    try:
        if NonSeekingReader(io.BytesIO(data), record_size_limit=2 * cfg.max_image_bytes).get_header().profile != PROFILE:
            raise ValueError("Unsupported MCAP profile")
        reader = NonSeekingReader(io.BytesIO(data), validate_crcs=True, record_size_limit=2 * cfg.max_image_bytes)
        for _, channel, message in reader.iter_messages(log_time_order=False):
            if channel.topic != PROFILE or channel.message_encoding != "json":
                raise ValueError("Unsupported MCAP topic/encoding")
            value = json.loads(message.data)
            if value["type"] == "manifest":
                if manifest is not None:
                    raise ValueError("Duplicate manifest")
                if not isinstance(value.get("session"), dict):
                    raise ValueError("Invalid source manifest")
                manifest = value
                continue
            if value["type"] != "record" or len(items) >= cfg.max_export_records:
                raise ValueError("Unsupported or excessive records")
            record = value["record"]
            if record["kind"] not in {"host", "resources", "client", "event", "command", "gap", "collector_error"}:
                raise ValueError("Unsupported record kind")
            payload = record["payload"]
            if record.get("frame_id") is not None and (not isinstance(record["frame_id"], str) or len(record["frame_id"]) > 150):
                raise ValueError("Invalid original frame identity")
            if not isinstance(payload, dict) or len(encode(payload).encode()) > cfg.max_item_bytes:
                raise ValueError("Invalid record payload")
            validate_payload(record["kind"], payload)
            timestamp = record["received_ns"]
            if type(timestamp) is not int or not 0 < timestamp <= 2**63-1:
                raise ValueError("Invalid host timestamp")
            frame = value.get("frame")
            if frame:
                jpeg = base64.b64decode(frame["jpeg_base64"], validate=True)
                if (len(jpeg) > cfg.max_image_bytes or not jpeg.startswith(b"\xff\xd8") or
                        hashlib.sha256(jpeg).hexdigest() != frame["sha256"] or frame["id"] != record["frame_id"]):
                    raise ValueError("Invalid original frame")
                if frame["id"] in frames and frames[frame["id"]] != jpeg:
                    raise ValueError("Conflicting original pixels for the same frame ID")
                frames[frame["id"]] = jpeg
            if record.get("sha256"):
                expected_frames.append((record.get("frame_id"), record["sha256"]))
            items.append({"kind": record["kind"], "payload": payload, "received_ns": timestamp,
                          "frame_id": record.get("frame_id"), "jpeg": frames.get(record.get("frame_id"))})
        if manifest is None or not items:
            raise ValueError("Missing manifest or records")
        for frame_id, digest in expected_frames:
            if frame_id not in frames or hashlib.sha256(frames[frame_id]).hexdigest() != digest:
                raise ValueError("Missing or conflicting referenced original frame")
        # Reject retained image claims without the exact original included.
        for item in items:
            if item["frame_id"] in frames:
                item["jpeg"] = frames[item["frame_id"]]
    except (McapError, ValueError, KeyError, TypeError, OverflowError, RecursionError, struct.error) as error:
        raise AssistantError("TELEMETRY_IMPORT_FORMAT", f"Invalid Scout MCAP: {error}") from None
    ident = store.create({"schema_version": 1, "method": "imported original MCAP records; never live state",
                          "original": manifest}, origin="imported", status="importing")
    try:
        store.append(ident, items)
        store.finish(ident, "imported", "read_only_import", manifest["session"].get("dropped", 0))
    except Exception:
        store.delete(ident)
        raise
    return {"id": ident, "records": len(items), "origin": "imported", "authority": "none"}
