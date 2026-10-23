"""Persistent, per-operation SQLite connections support concurrent requests."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3
import time
from .core import digest


class Store:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "agent.sqlite3"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS events (run_id TEXT, seq INTEGER, value TEXT NOT NULL, PRIMARY KEY(run_id,seq))")
            db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, value TEXT NOT NULL, PRIMARY KEY(kind,id))")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            with db:
                yield db
        finally:
            db.close()

    def cached(self, namespace, key):
        with self.connect() as db:
            row = db.execute("SELECT value, expires FROM cache WHERE key=?", (namespace + ":" + digest(key),)).fetchone()
        return json.loads(row[0]) if row and row[1] > time.time() else None

    def cache(self, namespace, key, value, ttl):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?)", (namespace + ":" + digest(key), json.dumps(value, ensure_ascii=False), time.time() + ttl))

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

    def append_event(self, run_id, event):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM events WHERE run_id=?", (run_id,)).fetchone()[0]
            db.execute("INSERT INTO events VALUES (?,?,?)", (run_id, seq, json.dumps(event, ensure_ascii=False)))

    def events(self, run_id):
        state = self.get('run', run_id)
        with self.connect() as db:
            rows = db.execute("SELECT seq,value FROM events WHERE run_id=? ORDER BY seq", (run_id,)).fetchall()
        return {'state': state, 'events': [{'sequence': seq, **json.loads(value)} for seq, value in rows]}
