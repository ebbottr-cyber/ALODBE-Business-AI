import asyncio
import csv
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import io
import json
import sqlite3
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from business_ai.catalog import Catalog, Observation, parse_csv, CSV_FIELDS, estimate, normalized_gtin
from business_ai.trendyol import TrendyolReader, SourceError
from business_ai.panel import create_app

GTIN='4006381333931'
TOKEN='x'*48
HEADERS={'Authorization':'Bearer '+TOKEN}


def observation(**kw):
    row=dict(market='N11',seller='seller a',product_code=GTIN,title='Test product',
             customer_price_try='300.50',observed_at=datetime.now(timezone.utc)-timedelta(seconds=1),
             source='operator export',stock=4)
    return Observation(**(row|kw))


def csv_string(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=CSV_FIELDS,lineterminator='\n')
    w.writeheader()
    for row in rows:
        w.writerow({k:row.get(k,'') for k in CSV_FIELDS})
    return buf.getvalue()


def test_catalog_compare_and_provenance(tmp_path):
    cat=Catalog(tmp_path/'db')
    old=observation(customer_price_try='200',observed_at=datetime.now(timezone.utc)-timedelta(days=4))
    latest=observation(customer_price_try='310',stock=0)
    cross=observation(market='HEPSIBURADA',seller='b',product_code='0'+GTIN,customer_price_try='320')
    stale=observation(market='TRENDYOL',seller='c',customer_price_try='100',observed_at=datetime.now(timezone.utc)-timedelta(days=3))
    assert cat.add([old,latest,cross,stale])['inserted']==4
    assert cat.add([cross])=={'inserted':0,'duplicates':1}
    result=cat.compare(GTIN)
    assert len(result['offers'])==3
    assert result['lowest_observed_price_try']=='320.00'
    assert result['demand']=='UNKNOWN' and result['market_coverage']=='UNKNOWN'
    assert len(Catalog(cat.path).recent())==4


def test_same_timestamp_conflict_and_non_gtin(tmp_path):
    cat=Catalog(tmp_path/'db')
    a=observation()
    b=a.model_copy(update={'customer_price_try':Decimal('100')})
    cat.add([a,b,observation(product_code='SELLER-SKU')])
    report=cat.compare(GTIN)
    assert report['lowest_observed_price_try'] is None
    assert normalized_gtin('SELLER-SKU') is None
    with pytest.raises(ValueError):cat.compare('SELLER-SKU')


def test_csv_atomic_and_source_validation(tmp_path):
    data=csv_string([observation().model_dump(mode='json')])
    assert parse_csv(data)[0].scope=='OPERATOR_OBSERVATION'
    with pytest.raises(ValueError):parse_csv(data.replace('300.50','NaN'))
    with pytest.raises(ValueError):parse_csv(data.replace('operator export',''))
    with pytest.raises(ValueError):parse_csv(data.replace('observed_at','date'))
    with pytest.raises(ValueError):parse_csv(csv_string([observation().model_dump(mode='json')|{'observed_at':'2026-01-01T01:00:00'}]))
    with pytest.raises(ValueError):observation(customer_price_try='1.001')
    with pytest.raises(ValueError):observation(observed_at=datetime.now(timezone.utc)+timedelta(days=1))


def test_margin_missing_or_explicit():
    assert estimate(Decimal('300'),{})['status']=='UNKNOWN'
    costs={k:Decimal('0') for k in ('purchase','commission','shipping','packaging','tax_adjustment','returns','advertising')}
    costs.update(purchase=Decimal('100'),commission=Decimal('50'))
    assert estimate(Decimal('300'),costs)['profit']=='150.00'
    with pytest.raises(ValueError):estimate(Decimal('300'),{'unknown':Decimal(10)})
    with pytest.raises(ValueError):estimate(Decimal('300'),{'purchase':Decimal('1E+999999')})


def trendyol_response():
    variant={'barcode':GTIN,'supplierId':123,'onSale':True,'archived':False,'blacklisted':False,'locked':False,
             'stock':{'quantity':10},'price':{'salePrice':250,'priceSeenByCustomer':220.5}}
    return {'page':0,'totalPages':2,'content':[{'title':'fixture','variants':[variant]}]}


def test_trendyol_get_contract():
    def handler(req):
        assert req.method=='GET'
        assert req.url.host=='apigw.trendyol.com'
        assert req.url.path=='/integration/product/sellers/123/products/approved'
        assert req.url.params['page']=='0' and req.url.params['size']=='20'
        assert req.headers['user-agent']=='123 - SelfIntegration'
        assert req.headers['authorization'].startswith('Basic ')
        return httpx.Response(200,json=trendyol_response())
    rows,status=asyncio.run(TrendyolReader('123','fixture-key','fixture-secret',transport=httpx.MockTransport(handler)).page())
    assert rows[0].customer_price_try==Decimal('220.50')
    assert rows[0].scope=='OWN_SELLER_API'
    assert status['more_pages'] and status['coverage']=='ONE_PAGE_ONLY'


@pytest.mark.parametrize('status',[301,401,403,429,503])
def test_trendyol_failure_no_retry(status):
    requests=[]
    def handler(req):
        requests.append(req)
        return httpx.Response(status,headers={'location':'https://example.invalid'})
    with pytest.raises(SourceError,match=f'TRENDYOL_HTTP_{status}'):
        asyncio.run(TrendyolReader('123','fixture-key','fixture-secret',transport=httpx.MockTransport(handler)).page())
    assert len(requests)==1


def test_trendyol_seller_mismatch_rejected():
    body=trendyol_response()
    body['content'][0]['variants'][0]['supplierId']=999
    r=TrendyolReader('123','fixture','fixture',transport=httpx.MockTransport(lambda _:httpx.Response(200,json=body)))
    with pytest.raises(SourceError): asyncio.run(r.page())


def test_product_api_flow(tmp_path,monkeypatch):
    monkeypatch.delenv('ALODBE_TRENDYOL_READ_ENABLED',raising=False)
    monkeypatch.setattr('business_ai.panel.memory_status',lambda _: {'can_start_small_task':True})
    with TestClient(create_app(path=tmp_path/'db',token=TOKEN),base_url='http://127.0.0.1') as c:
        assert c.get('/api/catalog').status_code==401
        assert c.post('/api/catalog/import',json={'csv':'invalid'}).status_code==401
        assert c.get('/api/catalog',headers=HEADERS).json()['observations']==[]
        csv_data=csv_string([observation().model_dump(mode='json')])
        assert c.post('/api/catalog/import',headers=HEADERS,json={'csv':csv_data}).json()['inserted']==1
        assert c.post('/api/catalog/import',headers=HEADERS,json={'csv':csv_data+'bad,row\n'}).status_code==400
        assert len(c.get('/api/catalog',headers=HEADERS).json()['observations'])==1
        r=c.get('/api/catalog/compare/'+GTIN,headers=HEADERS)
        assert r.json()['lowest_observed_price_try']=='300.50'
        r=c.post('/api/catalog/research',headers=HEADERS,json={'gtin':GTIN})
        assert r.status_code==201
        assert c.get('/api/jobs',headers=HEADERS).json()['jobs'][0]['role']=='commerce'
        assert c.post('/api/catalog/trendyol/read',headers=HEADERS,json={}).status_code==503


def test_worker_requires_verified_job(tmp_path):
    with pytest.raises(ValueError,match='verified shared Windows job'):
        create_app(path=tmp_path/'db',token=TOKEN,model_pid=1,enable_worker=True)


def test_trendyol_panel_read_stores_own_scope(tmp_path,monkeypatch):
    reader=TrendyolReader('123','fixture-key','fixture-secret',
                          transport=httpx.MockTransport(lambda _:httpx.Response(200,json=trendyol_response())))
    monkeypatch.setattr('business_ai.panel.TrendyolReader.from_env',lambda: reader)
    monkeypatch.setattr('business_ai.panel.memory_status',lambda _: {'can_start_small_task':True})
    with TestClient(create_app(path=tmp_path/'db',token=TOKEN),base_url='http://127.0.0.1') as c:
        assert c.post('/api/catalog/trendyol/read',json={}).status_code==401
        result=c.post('/api/catalog/trendyol/read',headers=HEADERS,json={})
        assert result.status_code==200 and result.json()['inserted']==1
        record=c.get('/api/catalog',headers=HEADERS).json()
        assert record['sources']['TRENDYOL']=='READ_SUCCEEDED'
        assert record['observations'][0]['scope']=='OWN_SELLER_API'
        assert 'fixture-secret' not in str(record)
        assert c.post('/api/catalog/trendyol/read',headers=HEADERS,json={}).status_code==429
