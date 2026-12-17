from fastapi.testclient import TestClient
from business_ai.panel import app

def test_panel():
    client = TestClient(app)
    assert 'ALODBE BUSINESS AI' in client.get('/').text
    assert client.get('/api/health').json()['external_actions_enabled'] is False
