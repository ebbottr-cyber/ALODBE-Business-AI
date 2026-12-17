import pytest
from business_ai.social import draft, parse_snapshot

def test_draft_only():
    assert draft('Deneme', 'INSTAGRAM')['published'] is False

def test_empty_feed():
    with pytest.raises(ValueError):
        parse_snapshot(b'')

def test_feed():
    raw = b'<rss version="2.0"><channel><title>Test</title><link>https://example.com</link><description>Test</description><item><title>Product</title><link>https://example.com/a</link></item></channel></rss>'
    assert parse_snapshot(raw)[0].title == 'Product'
