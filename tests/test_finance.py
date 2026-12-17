from datetime import date
from decimal import Decimal
from business_ai.finance import Entry, cash_flow, paper_sale

def test_scope_isolation():
    day = date(2026, 12, 17)
    entries = [Entry('PERSONAL', day, Decimal('100'), 'TRY', 'a'), Entry('BUSINESS', day, Decimal('200'), 'TRY', 'b'), Entry('PERSONAL', day, Decimal('-20'), 'TRY', 'c'), Entry('PERSONAL', day, Decimal('50'), 'USD', 'd')]
    assert cash_flow(entries, 'PERSONAL', 'TRY', day, day)['net'] == '80'

def test_paper():
    result = paper_sale(Decimal('100'), Decimal('60'), 2, Decimal('10'))
    assert result['contribution'] == '70'
    assert result['executed'] is False
