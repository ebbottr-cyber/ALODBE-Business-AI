"""Local, operator-entered finance ledger and social research/draft records."""
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field, field_validator
from .finance import Entry
from .social import draft,parse_snapshot

MAX_RECORDS=50000


class LedgerInput(BaseModel):
    scope: str
    day: date
    currency: str
    amount: Decimal
    reference: str=Field(min_length=1,max_length=250)

    @field_validator('amount')
    @classmethod
    def valid_amount(cls,v):
        if not v.is_finite() or not 0<abs(v)<=Decimal('100000000') or v!=v.quantize(Decimal('.01')):
            raise ValueError('invalid amount')
        return v

    def as_entry(self): return Entry(self.scope,self.day,self.amount,self.currency,self.reference.strip())


class DraftInput(BaseModel):
    platform: str
    text: str=Field(min_length=1,max_length=10000)


class Departments:
    def __init__(self,path):
        self.path=path
        with closing(self.connect()) as c,c:
            c.execute("""CREATE TABLE IF NOT EXISTS ledger_entries (
              id TEXT PRIMARY KEY, scope TEXT NOT NULL, day TEXT NOT NULL,
              currency TEXT NOT NULL, cents INTEGER NOT NULL, reference TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS ledger_scope_day ON ledger_entries(scope,currency,day)")
            c.execute("""CREATE TABLE IF NOT EXISTS social_drafts (
              id TEXT PRIMARY KEY, platform TEXT NOT NULL, text TEXT NOT NULL, created_at REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS social_evidence (
              id TEXT PRIMARY KEY,title TEXT NOT NULL,link TEXT NOT NULL,captured_at REAL NOT NULL)""")

    def connect(self): return sqlite3.connect(self.path,timeout=10)

    def add_entry(self,value):
        entry=value.as_entry()
        id=uuid.uuid4().hex
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT count(*) FROM ledger_entries').fetchone()[0]>=MAX_RECORDS:
                raise ValueError('ledger full')
            c.execute('INSERT INTO ledger_entries VALUES(?,?,?,?,?,?)',
              (id,entry.scope,entry.day.isoformat(),entry.currency,int(entry.amount*100),entry.reference))
        return {'id':id,'status':'OPERATOR_RECORDED','bank_verified':False}

    def ledger(self,scope,currency,start,end):
        if scope not in {'PERSONAL','BUSINESS','PAPER'} or currency not in {'TRY','USD','EUR'} or start>end:
            raise ValueError('invalid filter')
        params=(scope,currency,start.isoformat(),end.isoformat())
        where=' WHERE scope=? AND currency=? AND day>=? AND day<=?'
        with closing(self.connect()) as c:
            c.row_factory=sqlite3.Row
            total=c.execute("SELECT count(*),coalesce(sum(CASE WHEN cents>0 THEN cents ELSE 0 END),0),coalesce(sum(CASE WHEN cents<0 THEN -cents ELSE 0 END),0) FROM ledger_entries"+where,params).fetchone()
            rows=[dict(r) for r in c.execute("SELECT id,day,cents,reference FROM ledger_entries"+where+" ORDER BY day DESC,id DESC LIMIT 100",params)]
        def cash(cents):return str((Decimal(cents)/100).quantize(Decimal('.01')))
        for row in rows: row['amount']=cash(row.pop('cents'))
        return {'scope':scope,'currency':currency,'income':cash(total[1]),'expense':cash(total[2]),
                'net_flow':cash(total[1]-total[2]),'count':total[0],'entries':rows,'bank_verified':False}

    def add_draft(self,value):
        result=draft(value.text,value.platform)
        id=uuid.uuid4().hex
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT count(*) FROM social_drafts').fetchone()[0]>=MAX_RECORDS:
                raise ValueError('draft limit')
            c.execute('INSERT INTO social_drafts VALUES(?,?,?,?)',(id,value.platform,value.text,time.time()))
        return {'id':id,**result}

    def add_feed(self,raw):
        items=parse_snapshot(raw)
        now=time.time()
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            before=c.total_changes
            c.executemany('INSERT OR IGNORE INTO social_evidence VALUES(?,?,?,?)',
                          [(i.evidence_id,i.title,i.link,now) for i in items])
            if c.execute('SELECT count(*) FROM social_evidence').fetchone()[0]>MAX_RECORDS:
                raise ValueError('evidence limit')
            return {'inserted':c.total_changes-before,'observations':len(items),'trend_verified':False}

    def social(self):
        with closing(self.connect()) as c:
            c.row_factory=sqlite3.Row
            drafts=[dict(r)|{'status':'DRAFT','published':False} for r in c.execute('SELECT * FROM social_drafts ORDER BY created_at DESC,id DESC LIMIT 50')]
            items=[dict(r) for r in c.execute('SELECT * FROM social_evidence ORDER BY captured_at DESC,id DESC LIMIT 100')]
        return {'drafts':drafts,'observations':items,'external_publication_enabled':False,'trend_verified':False}
