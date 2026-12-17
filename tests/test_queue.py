from business_ai.queue import Queue
import pytest

def test_durable_claim(tmp_path):
    path = tmp_path/'jobs.sqlite3'
    q = Queue(path)
    job = q.submit('director','plan')
    q = Queue(path)
    assert q.claim('a')[0] == job
    assert q.claim('b') is None
    with pytest.raises(RuntimeError):
        q.finish(job,'b','wrong')
    q.finish(job,'a','ok')
    assert q.claim('a') is None
