from decimal import Decimal
from business_ai.core import RAM_LIMIT, can_start, contribution


def test_guard():
    assert can_start(1024**3, 1024**3, 4*1024**3)
    assert not can_start(7*1024**3, 1, 4*1024**3)
    assert not can_start(0, 1024**3, 1024**3)
    assert not can_start(0, RAM_LIMIT+1, 20*1024**3)


def test_contribution():
    assert contribution(Decimal('599'), [Decimal('250'), Decimal('65')]) == Decimal('284')
