"""Persistent, provenance-aware TRY observations. No scraping or purchases."""
import csv
import hashlib
import io
import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .commerce import MARKETS, Offer, opportunity

CSV_FIELDS = ('market','seller','product_code','title','customer_price_try','observed_at','source','stock')
MAX_CSV_BYTES = 512_000
MAX_ROWS = 1000
MAX_OBSERVATIONS = 100_000
FRESH_SECONDS = 48*3600
MAX_PRICE = Decimal('10000000')


def money(value):
    if isinstance(value, bool) or value is None:
        raise ValueError('price required')
    try:
        d = Decimal(str(value))
        if not d.is_finite() or not 0 < d <= MAX_PRICE or d != d.quantize(Decimal('.01')):
            raise ValueError('invalid TRY price')
        return d.quantize(Decimal('.01'))
    except (InvalidOperation, TypeError, OverflowError) as exc:
        raise ValueError('invalid TRY price') from exc


def normalized_gtin(code):
    try:
        return Offer('N11',code,Decimal(1),'validation').gtin.zfill(14)
    except ValueError:
        return None


class Observation(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    market: str
    seller: str = Field(min_length=1,max_length=150)
    product_code: str = Field(min_length=1,max_length=150)
    title: str = Field(min_length=1,max_length=500)
    customer_price_try: Decimal
    observed_at: datetime
    source: str = Field(min_length=1,max_length=500)
    stock: int | None = Field(default=None, ge=0,le=1_000_000_000)
    scope: str = 'OPERATOR_OBSERVATION'

    @field_validator('market')
    @classmethod
    def market_valid(cls,v):
        if v not in MARKETS: raise ValueError('unsupported marketplace')
        return v

    @field_validator('seller','product_code','title','source')
    @classmethod
    def text_valid(cls,v):
        v = v.strip()
        if not v or any(ord(c)<32 or ord(c)==127 for c in v):
            raise ValueError('invalid text')
        return v

    @field_validator('customer_price_try',mode='before')
    @classmethod
    def price_valid(cls,v): return money(v)

    @field_validator('observed_at')
    @classmethod
    def date_valid(cls,v):
        if v.tzinfo is None or v.utcoffset() is None:
            raise ValueError('timestamp requires time zone')
        if not 0 <= v.timestamp() <= time.time()+300:
            raise ValueError('observation time invalid')
        return v.astimezone(timezone.utc)

    @field_validator('scope')
    @classmethod
    def scope_valid(cls,v):
        if v not in {'OPERATOR_OBSERVATION','OWN_SELLER_API'}: raise ValueError('invalid scope')
        return v


def parse_csv(content: str):
    if not content or len(content.encode('utf-8')) > MAX_CSV_BYTES:
        raise ValueError('CSV size invalid')
    reader = csv.DictReader(io.StringIO(content.lstrip('\ufeff'),newline=''),strict=True)
    if reader.fieldnames != list(CSV_FIELDS):
        raise ValueError('CSV columns do not match template')
    rows = []
    for record in reader:
        if len(rows) == MAX_ROWS:
            raise ValueError('maximum 1000 rows per import')
        if None in record or any(v is None for v in record.values()):
            raise ValueError('malformed CSV row')
        record['stock'] = record['stock'] or None
        record['observed_at'] = datetime.fromisoformat(record['observed_at'].replace('Z','+00:00'))
        rows.append(Observation.model_validate(record))
    if not rows:
        raise ValueError('no observations')
    return rows


class Catalog:
    def __init__(self,path):
        self.path = path
        with closing(self.connect()) as c,c:
            c.execute('PRAGMA journal_mode=WAL')
            c.execute("""CREATE TABLE IF NOT EXISTS observations (
             id TEXT PRIMARY KEY, market TEXT NOT NULL, seller TEXT NOT NULL,
             product_code TEXT NOT NULL, gtin TEXT, title TEXT NOT NULL, price TEXT NOT NULL,
             observed_at REAL NOT NULL, source TEXT NOT NULL, stock INTEGER, scope TEXT NOT NULL)""")
            c.execute('CREATE INDEX IF NOT EXISTS observations_latest ON observations(gtin,observed_at)')

    def connect(self):
        return sqlite3.connect(self.path,timeout=10)

    def add(self, observations):
        if len(observations)>MAX_ROWS:
            raise ValueError('maximum 1000 rows per import')
        rows = []
        for value in observations:
            if not isinstance(value, Observation): raise ValueError('invalid observation')
            o = value
            digest = hashlib.sha256(json.dumps(o.model_dump(mode='json'),sort_keys=True,
                                    ensure_ascii=False).encode()).hexdigest()
            rows.append((digest,o.market,o.seller,o.product_code,normalized_gtin(o.product_code),
                         o.title,str(o.customer_price_try),o.observed_at.timestamp(),o.source,o.stock,o.scope))
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            before = c.total_changes
            c.executemany('INSERT OR IGNORE INTO observations VALUES(?,?,?,?,?,?,?,?,?,?,?)',rows)
            added = c.total_changes-before
            if c.execute('SELECT count(*) FROM observations').fetchone()[0]>MAX_OBSERVATIONS:
                raise ValueError('catalog full; export and review before further import')
            return {'inserted':added,'duplicates':len(rows)-added}

    def recent(self):
        with closing(self.connect()) as c:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute(
                'SELECT * FROM observations ORDER BY observed_at DESC,id DESC LIMIT 100')]

    def compare(self, code, now=None):
        gtin = normalized_gtin(code)
        if gtin is None: raise ValueError('valid GTIN required for exact matching')
        now = time.time() if now is None else now
        with closing(self.connect()) as c:
            c.row_factory = sqlite3.Row
            # Latest per market/seller. Scope is returned explicitly, never implies market-wide coverage.
            rows = c.execute("""SELECT * FROM (
                 SELECT *,row_number() OVER(PARTITION BY market,seller ORDER BY observed_at DESC,id DESC) rn,
                   count(*) OVER(PARTITION BY market,seller,observed_at) same_time
                 FROM observations WHERE gtin=? AND observed_at<=?
                 ) WHERE rn=1 ORDER BY market,seller LIMIT 201""",(gtin,now)).fetchall()
        if len(rows)>200:
            raise ValueError('too many sellers for bounded comparison')
        offers = [dict(r) for r in rows]
        for row in offers:
            row['fresh'] = now-row['observed_at'] <= FRESH_SECONDS
            # Multiple non-identical snapshots at the same timestamp are ambiguous.
            row['eligible'] = row['fresh'] and row['stock'] != 0 and row['same_time']==1
        eligible = sorted((r for r in offers if r['eligible']),key=lambda r:Decimal(r['price']))
        return {'gtin':gtin,'offers':offers,'lowest_observed_price_try':eligible[0]['price'] if eligible else None,
                'eligible_count':len(eligible),'market_coverage':'UNKNOWN','demand':'UNKNOWN',
                'note':'Only provided observations, not all offers; unknown stock is not verified.'}


def estimate(price, costs):
    # Explicit cost amounts in TRY, not guesses from the model or seller's listed price.
    allowed={'purchase','commission','shipping','packaging','tax_adjustment','returns','advertising'}
    if not costs.keys() <= allowed:
        raise ValueError('unexpected cost')
    for amount in costs.values():
        if amount is not None and (not amount.is_finite() or not 0 <= amount <= MAX_PRICE
                                   or amount != amount.quantize(Decimal('.01'))):
            raise ValueError('invalid cost amount')
    return opportunity(money(price),costs)
