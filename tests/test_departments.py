from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from business_ai.departments import Departments, LedgerInput, DraftInput
from business_ai.panel import create_app

TOKEN='b'*48
HEADERS={'Authorization':'Bearer '+TOKEN}
DAY=date(2026,12,17)
RAW=b'<rss version="2.0"><channel><title>Test</title><link>https://example.com</link><description>Test</description><item><title>Product</title><link>https://example.com/a</link></item></channel></rss>'


def entry(scope='PERSONAL',amount='100.55',currency='TRY'):
    return LedgerInput(scope=scope,day=DAY,amount=amount,currency=currency,reference='fixture')


def test_finance_persistence_and_separation(tmp_path):
    p=tmp_path/'db'
    d=Departments(p)
    d.add_entry(entry())
    d.add_entry(entry(amount='-20.10'))
    d.add_entry(entry(scope='BUSINESS'))
    d.add_entry(entry(scope='PAPER'))
    d.add_entry(entry(currency='USD'))
    d=Departments(p)
    result=d.ledger('PERSONAL','TRY',DAY,DAY)
    assert result['count']==2 and result['net_flow']=='80.45'
    assert result['income']=='100.55' and result['expense']=='20.10'
    assert not result['bank_verified']
    assert d.ledger('BUSINESS','TRY',DAY,DAY)['net_flow']=='100.55'
    assert d.ledger('PERSONAL','EUR',DAY,DAY)['count']==0
    with pytest.raises(ValueError):entry(amount='0.001')
    with pytest.raises(ValueError):d.add_entry(entry(scope='UNKNOWN'))


def test_social_persistence(tmp_path):
    p=tmp_path/'db'
    d=Departments(p)
    assert d.add_draft(DraftInput(platform='INSTAGRAM',text='Fixture'))['published'] is False
    assert d.add_feed(RAW)['inserted']==1
    assert d.add_feed(RAW)['inserted']==0
    result=Departments(p).social()
    assert result['drafts'][0]['status']=='DRAFT'
    assert not result['external_publication_enabled']
    assert not result['trend_verified'] and result['observations'][0]['link']=='https://example.com/a'
    with pytest.raises(ValueError):d.add_draft(DraftInput(platform='UNKNOWN',text='Fixture'))


def test_departments_api(tmp_path,monkeypatch):
    monkeypatch.setattr('business_ai.panel.memory_status',lambda _: {'can_start_small_task':True})
    with TestClient(create_app(path=tmp_path/'db',token=TOKEN),base_url='http://127.0.0.1') as c:
        assert c.get('/api/social').status_code==401
        assert c.get('/api/finance',params={'scope':'PERSONAL','currency':'TRY','start':str(DAY),'end':str(DAY)}).status_code==401
        assert c.post('/api/finance',headers=HEADERS,json=entry().model_dump(mode='json')).status_code==201
        r=c.get('/api/finance',headers=HEADERS,params={'scope':'PERSONAL','currency':'TRY','start':str(DAY),'end':str(DAY)})
        assert r.json()['net_flow']=='100.55'
        assert c.post('/api/social/draft',headers=HEADERS,json={'platform':'X','text':'test'}).status_code==201
        assert c.post('/api/social/import',headers=HEADERS,json={'xml':RAW.decode()}).json()['inserted']==1
        assert c.get('/api/social',headers=HEADERS).json()['drafts'][0]['published'] is False


def test_memory_hold_blocks_mutation(tmp_path,monkeypatch):
    monkeypatch.setattr('business_ai.panel.memory_status',lambda _: {'can_start_small_task':False})
    with TestClient(create_app(path=tmp_path/'db',token=TOKEN),base_url='http://127.0.0.1') as c:
        assert c.post('/api/finance',headers=HEADERS,json=entry().model_dump(mode='json')).status_code==503
        assert c.post('/api/social/draft',headers=HEADERS,json={'platform':'X','text':'test'}).status_code==503
