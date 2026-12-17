import pytest
from business_ai.research import validate_source

def test_source_policy():
    validate_source('https://example.com/product', {'example.com'})
    for url in ['http://example.com', 'https://example.com.evil.test', 'https://user@example.com', 'https://example.com:8080']:
        with pytest.raises(ValueError):
            validate_source(url, {'example.com'})
