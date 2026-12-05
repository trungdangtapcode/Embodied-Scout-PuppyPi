from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from teach_and_find.storage import EvidenceStore, MIGRATIONS


def test_read_current_schema_while_another_connection_reserves_write(tmp_path):
    def read_sessions():
        with EvidenceStore(tmp_path) as reader:
            return reader.db.execute("SELECT COUNT(*) FROM tracking_sessions").fetchone()[0]

    with EvidenceStore(tmp_path) as writer, ThreadPoolExecutor(max_workers=1) as workers:
        writer.db.execute("BEGIN IMMEDIATE")
        try:
            assert workers.submit(read_sessions).result(timeout=1) == 0
        finally:
            writer.db.rollback()


def test_concurrent_first_open_migrates_once(tmp_path):
    start = Barrier(3, timeout=2)

    def open_version():
        start.wait()
        with EvidenceStore(tmp_path) as store:
            return store.db.execute("PRAGMA user_version").fetchone()[0]

    with ThreadPoolExecutor(max_workers=3) as workers:
        assert list(workers.map(lambda _: open_version(), range(3))) == [len(MIGRATIONS)] * 3
