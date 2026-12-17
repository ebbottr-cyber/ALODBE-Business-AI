from fastapi.testclient import TestClient
from business_ai.panel import create_app

TOKEN = 'a'*48
HEADERS = {'Authorization':'Bearer '+TOKEN}


def test_panel(tmp_path):
    with TestClient(create_app(path=tmp_path/'jobs.sqlite3', token=TOKEN), base_url='http://127.0.0.1') as client:
        assert 'ALODBE BUSINESS AI' in client.get('/').text
        assert client.get('/api/health').json()['external_actions_enabled'] is False
        assert client.get('/api/jobs').status_code == 401
        assert client.get('/api/resources').status_code == 401
        assert client.get('/api/jobs', headers={'Authorization':'Bearer wrong'}).status_code == 401
        assert client.get('/api/jobs', headers={**HEADERS,'Host':'evil.test'}).status_code == 400
        response = client.post('/api/jobs', headers=HEADERS,
            json={'role':'finance','question':'Örnek kârlılık','evidence':'100 TL'})
        assert response.status_code == 201
        job = response.json()['id']
        data = client.get('/api/jobs', headers=HEADERS).json()
        assert data['worker'] == 'DISABLED'
        assert data['jobs'][0]['id'] == job
        assert data['jobs'][0]['state'] == 'QUEUED'
        assert client.delete('/api/jobs/'+job, headers=HEADERS).status_code == 200
        assert client.get('/api/jobs', headers=HEADERS).json()['jobs'][0]['state'] == 'CANCELLED'
        assert client.delete('/api/jobs/'+job, headers=HEADERS).status_code == 409
        assert client.get('/api/jobs', headers=HEADERS).headers['cache-control'] == 'no-store'


def test_no_token_fails_closed(tmp_path):
    with TestClient(create_app(path=tmp_path/'jobs.sqlite3', token=''), base_url='http://localhost') as client:
        assert client.get('/api/jobs', headers=HEADERS).status_code == 503
