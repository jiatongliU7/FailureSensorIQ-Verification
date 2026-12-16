"""Thread-local SQLite sessions with a separate commit per durable operation."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3
import time
from concurrent.futures import Future
from copy import deepcopy
from threading import Lock, local
from .core import digest


class Store:
    def __init__(self, directory):
        self._thread = local()
        self._pending = {}
        self._lock = Lock()
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "agent.sqlite3"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS events (run_id TEXT, seq INTEGER, value TEXT NOT NULL, PRIMARY KEY(run_id,seq))")
            db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, value TEXT NOT NULL, PRIMARY KEY(kind,id))")

    @contextmanager
    def session(self):
        """Reuse a connection within a request. Never hold a transaction over network I/O."""
        if getattr(self._thread, 'db', None) is not None:
            yield self._thread.db
            return
        db = sqlite3.connect(self.path, timeout=30)
        self._thread.db = db
        try:
            yield db
        finally:
            del self._thread.db
            db.close()

    @contextmanager
    def connect(self):
        with self.session() as db, db:
            yield db

    def cached(self, namespace, key):
        with self.connect() as db:
            row = db.execute("SELECT value, expires FROM cache WHERE key=?", (namespace + ":" + digest(key),)).fetchone()
        return json.loads(row[0]) if row and row[1] > time.time() else None

    def cache(self, namespace, key, value, ttl):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?)", (namespace + ":" + digest(key), json.dumps(value, ensure_ascii=False), time.time() + ttl))

    def get_or_compute(self, namespace, key, ttl, load):
        """Share identical in-flight cacheable calls within one agent, including failures."""
        token = (namespace, digest(key))
        with self._lock:
            future = self._pending.get(token)
            owner = future is None
            if owner:
                future = self._pending[token] = Future()
        if not owner:
            return deepcopy(future.result()), True

        # Never wait on a network call while holding the lock or a transaction.
        try:
            value = self.cached(namespace, key)
            hit = value is not None
            if not hit:
                value = load()
                self.cache(namespace, key, value, ttl)
            future.set_result(deepcopy(value))
            return value, hit
        except BaseException as exc:
            future.set_exception(exc)
            raise
        finally:
            with self._lock:
                del self._pending[token]

    def put(self, kind, record_id, value):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO records VALUES (?,?,?)", (kind, record_id, json.dumps(value, ensure_ascii=False)))

    def get(self, kind, record_id):
        if not isinstance(record_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", record_id):
            raise ValueError("Invalid record ID")
        with self.connect() as db:
            row = db.execute("SELECT value FROM records WHERE kind=? AND id=?", (kind, record_id)).fetchone()
        if not row:
            raise KeyError(record_id)
        return json.loads(row[0])

    def append_event(self, run_id, event, state=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM events WHERE run_id=?", (run_id,)).fetchone()[0]
            db.execute("INSERT INTO events VALUES (?,?,?)", (run_id, seq, json.dumps(event, ensure_ascii=False)))

            if state is not None:
                db.execute("INSERT OR REPLACE INTO records VALUES ('run',?,?)",
                           (run_id, json.dumps(state, ensure_ascii=False)))

    def events(self, run_id):
        # Read the state and its event log from one WAL snapshot.
        if not isinstance(run_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", run_id):
            raise ValueError("Invalid record ID")
        with self.connect() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT value FROM records WHERE kind='run' AND id=?", (run_id,)).fetchone()
            if not row:
                raise KeyError(run_id)
            state = json.loads(row[0])
            rows = db.execute("SELECT seq,value FROM events WHERE run_id=? ORDER BY seq", (run_id,)).fetchall()
        return {'state': state, 'events': [{'sequence': seq, **json.loads(value)} for seq, value in rows]}
