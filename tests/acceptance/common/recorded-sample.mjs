import { execFileSync } from "node:child_process";

export function setRecordedSampleImage({ store, action, id, ordinal, frameId, sha, source }) {
  execFileSync("python3", ["-c", `
import hashlib, json, sqlite3, sys
from pathlib import Path

store, action, session, ordinal, frame, sha, source = sys.argv[1:]
db_path = Path(store) / "console-recordings.sqlite3"
with sqlite3.connect(db_path.as_uri() + "?mode=rw", uri=True) as db:
    stored = db.execute("SELECT metadata,jpeg FROM samples WHERE session_id=? AND ordinal=?", (session, ordinal)).fetchone()
    assert stored and json.loads(stored[0])["frame_id"] == frame
    if action == "remove":
        assert stored[1] is not None and hashlib.sha256(stored[1]).hexdigest() == sha
        blob = None
    elif action == "restore":
        assert stored[1] is None
        blob = Path(source).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == sha
    else:
        raise ValueError(action)
    db.execute("UPDATE samples SET jpeg=? WHERE session_id=? AND ordinal=?", (blob, session, ordinal))
`, store, action, id, String(ordinal), frameId, sha, source]);
}
