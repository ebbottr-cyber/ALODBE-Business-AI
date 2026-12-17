"""Local finance primitives; no banking or external write access."""
from decimal import Decimal
from datetime import date
from dataclasses import dataclass

@dataclass(frozen=True)
class Entry:
    scope: str
    day: date
    amount: Decimal
    currency: str
    reference: str

    def __post_init__(self):
        if self.scope not in ('PERSONAL', 'BUSINESS', 'PAPER'):
            raise ValueError('invalid scope')
        if not self.amount.is_finite() or not self.reference:
            raise ValueError('invalid entry')
        if self.currency not in ('TRY', 'USD', 'EUR'):
            raise ValueError('unsupported currency')

def cash_flow(entries: list[Entry], scope: str, currency: str, start: date, end: date):
    if scope not in ('PERSONAL', 'BUSINESS', 'PAPER') or currency not in ('TRY', 'USD', 'EUR') or start > end:
        raise ValueError('invalid filter')
    selected = [e for e in entries if e.scope == scope and e.currency == currency and start <= e.day <= end]
    income = sum((e.amount for e in selected if e.amount > 0), Decimal(0))
    expense = -sum((e.amount for e in selected if e.amount < 0), Decimal(0))
    return {'scope': scope, 'currency': currency, 'income': str(income), 'expense': str(expense), 'net': str(income-expense), 'count': len(selected)}

def paper_sale(price: Decimal, unit_cost: Decimal, quantity: int, fees: Decimal):
    if type(quantity) is not int or quantity <= 0 or any(not x.is_finite() or x < 0 for x in (price, unit_cost, fees)):
        raise ValueError('invalid scenario')
    return {'mode': 'SIMULATION', 'revenue': str(price*quantity), 'cost': str(unit_cost*quantity+fees), 'contribution': str((price-unit_cost)*quantity-fees), 'executed': False}
