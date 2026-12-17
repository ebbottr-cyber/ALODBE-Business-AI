"""Durable local queue; expired jobs require explicit review."""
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
            c.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, role TEXT NOT NULL, question TEXT NOT NULL,
                state TEXT NOT NULL, due REAL NOT NULL, lease REAL,
                owner TEXT, result TEXT)""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def submit(self, role, question, due=None):
        if role not in ROLES or not question.strip() or len(question)>4000:
            raise ValueError('invalid task')
        job = uuid.uuid4().hex
        with closing(self.connect()) as c, c:
            c.execute("INSERT INTO jobs(id,role,question,state,due) VALUES(?,?,?,'QUEUED',?)",
                      (job,role,question,time.time() if due is None else due))
        return job

    def claim(self, owner):
        now = time.time()
        with closing(self.connect()) as c, c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("UPDATE jobs SET state='REVIEW' WHERE state='RUNNING' AND lease<=?",(now,))
            row = c.execute("SELECT id,role,question FROM jobs WHERE state='QUEUED' AND due<=? ORDER BY due,id LIMIT 1",(now,)).fetchone()
            if row:
                c.execute("UPDATE jobs SET state='RUNNING',owner=?,lease=? WHERE id=?",(owner,now+240,row[0]))
            return row

    def finish(self, job, owner, result, success=True):
        with closing(self.connect()) as c, c:
            cur = c.execute("UPDATE jobs SET state=?,result=? WHERE id=? AND owner=? AND state='RUNNING' AND lease>?",
                            ('DONE' if success else 'FAILED',result[:64000],job,owner,time.time()))
            if cur.rowcount != 1:
                raise RuntimeError('lease lost')
