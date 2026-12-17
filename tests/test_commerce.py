from decimal import Decimal
from business_ai.commerce import Offer, compare, opportunity

def test_compare():
    a = Offer('TRENDYOL', '4006381333931', Decimal('100'), 'fixture-a')
    b = Offer('N11', '04006381333931', Decimal('90'), 'fixture-b')
    assert list(compare([a,b]).values())[0] == [b,a]

def test_missing_cost():
    assert opportunity(Decimal('100'), {})['status'] == 'UNKNOWN'
