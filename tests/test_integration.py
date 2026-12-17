import asyncio
import json
import sqlite3
import time

import httpx
import pytest

from business_ai.local_model import LocalOffice, MODEL, OLLAMA_URL
from business_ai.office import Task
from business_ai.queue import Queue
from business_ai.worker import run_worker
from business_ai.core import can_start, RAM_LIMIT


def fake_response(request):
    assert str(request.url) == OLLAMA_URL
    body = json.loads(request.content)
    assert body['model'] == MODEL and body['stream'] is False
    assert body['keep_alive'] == 0 and 'tools' not in body
    assert body['options']['num_ctx'] == 4096
    assert 'kanıt' in body['messages'][1]['content']
    return httpx.Response(200,json={'model':MODEL,'done':True,'done_reason':'stop','message':{
        'content':json.dumps({'summary':'Test', 'unknowns':['Satış'], 'proposed_next_roles':['finance','unknown','commerce','finance']})}})


def test_local_http_contract():
    result = asyncio.run(LocalOffice(transport=httpx.MockTransport(fake_response)).run(Task('commerce','Fiyat?','kanıt')))
    assert result['report']['proposed_next_roles'] == ['finance']
    assert result['verified'] is False and result['external_actions'] is False


def test_reject_unfinished():
    mock = httpx.MockTransport(lambda _: httpx.Response(200,json={'model':MODEL,'done':False}))
    with pytest.raises(ValueError):
        asyncio.run(LocalOffice(transport=mock).run(Task('social','test')))


def test_worker_end_to_end(tmp_path):
    async def scenario():
        q = Queue(tmp_path/'db.sqlite3')
        job = q.submit('commerce','test',evidence='kanıt')
        stop = asyncio.Event()
        task = asyncio.create_task(run_worker(q, LocalOffice(transport=httpx.MockTransport(fake_response)), stop, lambda:True, interval=.01))
        try:
            async with asyncio.timeout(5):
                while q.list()[0]['state'] != 'DONE':
                    await asyncio.sleep(.01)
            row = q.list()[0]
            assert row['id'] == job and json.loads(row['result'])['report']['summary']=='Test'
        finally:
            stop.set()
            await task
    asyncio.run(scenario())


def test_lease_review_blocks_more_jobs(tmp_path):
    q = Queue(tmp_path/'db.sqlite3')
    first = q.submit('director','first')
    q.claim('worker')
    q.submit('finance','second')
    with sqlite3.connect(q.path) as c:
        c.execute('UPDATE jobs SET lease=? WHERE id=?',(time.time()-1,first))
    assert q.claim('other') is None
    assert {r['state'] for r in q.list()} == {'QUEUED','REVIEW'}


def test_existing_database_migration(tmp_path):
    p = tmp_path/'db.sqlite3'
    with sqlite3.connect(p) as c:
        c.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY, role TEXT NOT NULL, question TEXT NOT NULL, state TEXT NOT NULL, due REAL NOT NULL, lease REAL, owner TEXT, result TEXT)')
        c.execute("INSERT INTO jobs(id,role,question,state,due) VALUES('old','director','old question','QUEUED',0)")
    q = Queue(p)
    assert q.claim('worker') == ('old','director','old question','')


def test_forecast_threshold():
    assert not can_start(3*1024**3,4*1024**3,12*1024**3)
    assert not can_start(0,1,1024**3)
    assert can_start(1024**3,4*1024**3,10*1024**3)


def test_worker_uncertain_failure_blocks_next_job(tmp_path):
    class FailedOffice:
        async def run(self, task):
            raise TimeoutError()
    async def scenario():
        q = Queue(tmp_path/'db.sqlite3')
        q.submit('commerce','first',due=0)
        q.submit('finance','second',due=1)
        stop = asyncio.Event()
        task = asyncio.create_task(run_worker(q, FailedOffice(), stop, lambda:True, interval=.01))
        try:
            async with asyncio.timeout(5):
                while not any(r['state']=='REVIEW' for r in q.list()):
                    await asyncio.sleep(.01)
            assert {r['state'] for r in q.list()} == {'QUEUED','REVIEW'}
            assert q.claim('other') is None
        finally:
            stop.set()
            await task
    asyncio.run(scenario())
