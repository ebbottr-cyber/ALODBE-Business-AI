"""Durable local queue; expired jobs require explicit review."""
import math
import sqlite3
import time
import uuid
from contextlib import closing
from .office import ROLES

class Queue:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as c, c:
            c.execute('PRAGMA journal_mode=WAL')
            c.execute('BEGIN IMMEDIATE')
            c.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, role TEXT NOT NULL, question TEXT NOT NULL,
                state TEXT NOT NULL, due REAL NOT NULL, lease REAL,
                owner TEXT, result TEXT, evidence TEXT NOT NULL DEFAULT '')""")
            if 'evidence' not in {row[1] for row in c.execute('PRAGMA table_info(jobs)')}:
                c.execute("ALTER TABLE jobs ADD COLUMN evidence TEXT NOT NULL DEFAULT ''")
            c.execute("CREATE INDEX IF NOT EXISTS jobs_due ON jobs(state,due)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def submit(self, role, question, due=None, evidence=''):
        if role not in ROLES or not question.strip() or len(question)>4000 or len(evidence)>16000:
            raise ValueError('invalid task')
        due = time.time() if due is None else due
        if not math.isfinite(due):
            raise ValueError('invalid due')
        job = uuid.uuid4().hex
        with closing(self.connect()) as c, c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT count(*) FROM jobs WHERE state IN ('QUEUED','RUNNING')").fetchone()[0] >= 200:
                raise ValueError('queue full')
            c.execute("INSERT INTO jobs(id,role,question,state,due,evidence) VALUES(?,?,?,'QUEUED',?,?)",
                      (job,role,question,due,evidence))
        return job

    def claim(self, owner):
        now = time.time()
        with closing(self.connect()) as c, c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("UPDATE jobs SET state='REVIEW' WHERE state='RUNNING' AND lease<=?",(now,))
            # Do not dispatch more work while another job is live or uncertain.
            if c.execute("SELECT 1 FROM jobs WHERE state IN ('RUNNING','REVIEW') LIMIT 1").fetchone():
                return None
            row = c.execute("SELECT id,role,question,evidence FROM jobs WHERE state='QUEUED' AND due<=? ORDER BY due,id LIMIT 1",(now,)).fetchone()
            if row:
                c.execute("UPDATE jobs SET state='RUNNING',owner=?,lease=? WHERE id=?",(owner,now+240,row[0]))
            return row

    def finish(self, job, owner, result, success=True):
        if len(result) > 64000:
            result, success = 'RESULT_TOO_LARGE', False
        with closing(self.connect()) as c, c:
            cur = c.execute("UPDATE jobs SET state=?,result=? WHERE id=? AND owner=? AND state='RUNNING' AND lease>?",
                            ('DONE' if success else 'FAILED',result,job,owner,time.time()))
            if cur.rowcount != 1:
                raise RuntimeError('lease lost')

    def review(self, job, owner, reason):
        with closing(self.connect()) as c, c:
            cur = c.execute("UPDATE jobs SET state='REVIEW',result=? WHERE id=? AND owner=? AND state='RUNNING'",
                            (reason[:500],job,owner))
            if cur.rowcount != 1:
                raise RuntimeError('ownership lost')

    def list(self):
        with closing(self.connect()) as c:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute(
                "SELECT id,role,question,state,due,result FROM jobs ORDER BY due DESC,id DESC LIMIT 100")]

    def cancel(self, job):
        with closing(self.connect()) as c, c:
            return c.execute("UPDATE jobs SET state='CANCELLED' WHERE id=? AND state='QUEUED'",(job,)).rowcount == 1
