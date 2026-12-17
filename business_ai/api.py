from fastapi import FastAPI
from .core import memory_status

app = FastAPI(title='ALODBE Business AI', version='1.0.1')

@app.get('/health')
def health():
    return {'status': 'ok', 'stage': 'foundation', 'external_actions_enabled': False,
            'marketplace_connections': 'NOT_CONFIGURED'}

@app.get('/resources')
def resources():
    return memory_status()
