"""Offline product opportunity primitives; no live marketplace access."""
from dataclasses import dataclass
from decimal import Decimal

MARKETS = frozenset({'TRENDYOL', 'HEPSIBURADA', 'N11'})

@dataclass(frozen=True)
class Offer:
    market: str
    gtin: str
    price: Decimal
    source: str

    def __post_init__(self):
        if self.market not in MARKETS or not self.price.is_finite() or self.price <= 0:
            raise ValueError('invalid offer')
        if len(self.gtin) not in (8, 12, 13, 14) or not self.gtin.isascii() or not self.gtin.isdigit():
            raise ValueError('invalid GTIN')
        digits = [int(c) for c in self.gtin]
        if (sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits[:-1]))) + digits[-1]) % 10:
            raise ValueError('invalid GTIN checksum')
        if not self.source:
            raise ValueError('source required')

def compare(offers: list[Offer]):
    groups = {}
    for offer in offers:
        groups.setdefault(offer.gtin.zfill(14), []).append(offer)
    return {key: sorted(items, key=lambda x: x.price) for key, items in groups.items()}

def opportunity(price: Decimal, costs: dict[str, Decimal | None]):
    required = {'purchase', 'commission', 'shipping', 'packaging', 'tax_adjustment', 'returns', 'advertising'}
    if not price.is_finite() or price <= 0:
        raise ValueError('invalid price')
    missing = sorted(k for k in required if costs.get(k) is None)
    if missing:
        return {'status': 'UNKNOWN', 'missing': missing}
    if any(not costs[k].is_finite() or costs[k] < 0 for k in required):
        raise ValueError('invalid costs')
    profit = price - sum((costs[k] for k in required), Decimal(0))
    return {'status': 'ESTIMATE', 'profit': str(profit), 'margin': str(profit / price), 'demand': 'UNKNOWN'}
