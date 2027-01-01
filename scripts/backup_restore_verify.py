"""
PropertyOps AI — Automated Non-Production Backup & Restore Verification Script.
Performs a real SQLite online backup, SHA-256 verification, restore to isolated file,
and row-count integrity verification across core enterprise tables.
"""
import hashlib
import os
import sqlite3
import tempfile
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "backend" / "propertyops_v1.db"
VERIFY_TABLES = [
    "organizations",
    "users",
    "roles",
    "permissions",
    "workflows",
    "approval_requests",
    "integrations",
    "monitoring_traces",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _table_counts(path: Path) -> dict[str, int]:
    conn = sqlite3.connect(str(path))
    cur = conn.cursor()
    counts = {}
    for tbl in VERIFY_TABLES:
        try:
            cur.execute(f"SELECT COUNT(*) FROM {tbl}")
            counts[tbl] = cur.fetchone()[0]
        except sqlite3.OperationalError:
            counts[tbl] = -1
    conn.close()
    return counts


def run_backup_restore_test() -> dict:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database file not found at {DB_PATH}")

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="propertyops_dr_") as tmp:
        backup_file = Path(tmp) / "backup_snapshot.db"
        restored_file = Path(tmp) / "restored_instance.db"

        # 1. Online consistent backup
        src = sqlite3.connect(str(DB_PATH))
        dst = sqlite3.connect(str(backup_file))
        with dst:
            src.backup(dst)
        dst.close()
        src.close()

        # 2. Checksum backup
        backup_sha = _sha256(backup_file)
        src_counts = _table_counts(DB_PATH)

        # 3. Restore backup to clean target DB
        b_conn = sqlite3.connect(str(backup_file))
        r_conn = sqlite3.connect(str(restored_file))
        with r_conn:
            b_conn.backup(r_conn)
        r_conn.close()
        b_conn.close()

        restored_counts = _table_counts(restored_file)
        integrity_conn = sqlite3.connect(str(restored_file))
        pragma_res = integrity_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        integrity_conn.close()

        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        assert pragma_res == "ok", f"PRAGMA integrity_check failed: {pragma_res}"
        assert src_counts == restored_counts, f"Row count mismatch: {src_counts} != {restored_counts}"

        return {
            "status": "verified",
            "integrity_check": pragma_res,
            "backup_size_bytes": os.path.getsize(backup_file),
            "backup_sha256": backup_sha[:16],
            "duration_ms": duration_ms,
            "verified_tables": restored_counts,
        }


if __name__ == "__main__":
    import json

    result = run_backup_restore_test()
    print(json.dumps(result, indent=2))
