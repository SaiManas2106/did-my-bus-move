"""Transactional local checkpoint. Only summary records and comparisons are served."""
from contextlib import contextmanager, closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import zlib

ROUTES = ("1", "150", "600")
DAYS = 7
HISTORY = 60
MAX_REPORT = 32 * 1024**2


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def digest(raw):
    return sha256(raw).hexdigest()


class IntegrityError(ValueError):
    pass


def _event_id(seq, event, checksum):
    # This is the original ID format. Preserve old event order and missing
    # optional fields until after verification so older databases still work.
    return digest(encode([seq, event, checksum]))[:24]


class Store:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.directory = directory
        self.database = directory / "monitor.sqlite3"
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS baseline(
                    id INTEGER PRIMARY KEY CHECK(id=1), meta TEXT NOT NULL,
                    payload BLOB NOT NULL, checksum TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS candidate(
                    id INTEGER PRIMARY KEY CHECK(id=1), meta TEXT NOT NULL,
                    payload BLOB NOT NULL, checksum TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS progress(
                    id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL, checksum TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS checks(
                    seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, event TEXT NOT NULL,
                    report BLOB, checksum TEXT);
            """)

    def connect(self):
        return sqlite3.connect(self.database, timeout=1.5)

    @contextmanager
    def writer(self):
        # A concurrent reader sees the last complete check. A second writer
        # cannot start another download against an obsolete baseline.
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def baseline(db, *, candidate=False):
        table = "candidate" if candidate else "baseline"
        record = db.execute(f"SELECT meta, payload, checksum FROM {table} WHERE id=1").fetchone()
        if not record:
            return None, None
        meta, payload, checksum = record
        if digest(meta.encode() + payload) != checksum:
            raise IntegrityError("Stored baseline failed verification")
        return json.loads(meta), payload

    @staticmethod
    def checkpoint(db, replacement, *, candidate=False):
        table = "candidate" if candidate else "baseline"
        metadata, payload = replacement
        meta = encode(metadata)
        db.execute(f"INSERT OR REPLACE INTO {table} VALUES(1,?,?,?)",
                   (meta.decode(), payload, digest(meta + payload)))

    @staticmethod
    def progress(db):
        record = db.execute("SELECT state, checksum FROM progress WHERE id=1").fetchone()
        if not record:
            return None
        state, checksum = record
        if digest(state.encode()) != checksum:
            raise IntegrityError("Stored source history failed verification")
        return json.loads(state)

    @staticmethod
    def save_progress(db, progress):
        raw = encode(progress)
        db.execute("INSERT OR REPLACE INTO progress VALUES(1,?,?)", (raw.decode(), digest(raw)))

    @staticmethod
    def history(db):
        events = []
        rows = db.execute("SELECT seq,id,event,checksum,report IS NOT NULL FROM checks ORDER BY seq DESC")
        previous = None
        for seq, key, content, checksum, has_report in rows:
            try:
                event = json.loads(content)
                if (not isinstance(event, dict) or event.pop("id", None) != key
                        or key != _event_id(seq, event, checksum)
                        or bool(has_report) != (checksum is not None)
                        or previous is not None and seq != previous - 1):
                    raise IntegrityError("Stored check failed verification")
            except (TypeError, ValueError, RecursionError) as exc:
                raise IntegrityError("Stored check history failed verification") from exc
            previous = seq
            events.append({**event, "id": key})
        return events

    @staticmethod
    def save(db, event, raw=None, replacement=None):
        seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM checks").fetchone()[0]
        checksum = digest(raw) if raw is not None else None
        event.pop("id", None)
        event["id"] = _event_id(seq, event, checksum)
        if replacement:
            Store.checkpoint(db, replacement)
        if event.get("status") in {"updated", "reissued", "baseline", "unchanged"}:
            db.execute("DELETE FROM candidate")
        db.execute("INSERT INTO checks(seq,id,event,report,checksum) VALUES(?,?,?,?,?)", (
            seq, event["id"], encode(event).decode(), zlib.compress(raw, 3) if raw is not None else None,
            checksum))
        db.execute("DELETE FROM checks WHERE seq <= (SELECT MAX(seq) FROM checks)-?", (HISTORY,))

    def status(self, *, mode="local", interval=None, due=None, include_week=False):
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            data = self.snapshot(db, mode=mode, interval=interval, due=due)
            if include_week and mode == "local":
                from .transition import snapshot
                from .assessment import assess
                try:
                    data["pilotWeek"] = snapshot(data, db)
                    data["pilotAssessment"] = assess(data["pilotWeek"])
                except (KeyError, TypeError, ValueError):
                    # Preserve diagnostics and publication history on optional audit failure.
                    data.setdefault("pilotWeek", None)
                    data["pilotAssessment"] = None
                from .verification import verify_snapshot
                try:
                    data["pilotVerification"] = verify_snapshot(data, data["pilotWeek"], db)
                except (KeyError, TypeError, ValueError):
                    # An optional independent check cannot replace the original observations.
                    data["pilotVerification"] = None
            return data

    @staticmethod
    def snapshot(db, *, mode="local", interval=None, due=None):
        events = Store.history(db)
        try:
            progress = Store.progress(db) if mode == "local" else None
        except IntegrityError:
            # The last recorded failure must remain visible for diagnosis.
            if not events or events[0].get("issue") != "integrity":
                raise
            progress = None
        for event in events:
            event.setdefault("inputs", None)
        data = {"format": "bus-monitor/1", "mode": mode, "routes": list(ROUTES), "days": DAYS,
                "intervalMinutes": interval, "nextCheck": due, "events": events}
        if progress and progress["published"]:
            data["latestPublication"] = progress["published"]
        if mode == "local" and events and db.execute("SELECT MIN(seq) FROM checks").fetchone()[0] > 1:
            data["historyPruned"] = True
        return data

    def report(self, event_id):
        with closing(self.connect()) as db:
            record = db.execute("SELECT report,checksum FROM checks WHERE id=?", (event_id,)).fetchone()
        if not record or record[0] is None:
            return None
        try:
            decoder = zlib.decompressobj()
            raw = decoder.decompress(record[0], MAX_REPORT + 1)
        except zlib.error as exc:
            raise IntegrityError("Unreadable comparison") from exc
        if not decoder.eof or decoder.unused_data or len(raw) > MAX_REPORT or digest(raw) != record[1]:
            raise IntegrityError("Comparison failed verification")
        return raw
