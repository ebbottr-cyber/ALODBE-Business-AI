import asyncio
import pytest
from business_ai.office import Office, Task, ROLES

def test_roles():
    assert set(ROLES) == {'director','commerce','finance','social','growth'}

def test_invalid_role():
    with pytest.raises(ValueError):
        asyncio.run(Office(None).run(Task('unknown','test')))

def test_input_bound():
    with pytest.raises(ValueError):
        asyncio.run(Office(None).run(Task('director','x'*4001)))
