"""Offline RSS processing; no network fetch or publishing."""
from dataclasses import dataclass
from hashlib import sha256

MAX_FEED_BYTES = 512_000

@dataclass(frozen=True)
class TrendItem:
    title: str
    link: str
    evidence_id: str

def parse_snapshot(raw: bytes) -> list[TrendItem]:
    if not raw or len(raw) > MAX_FEED_BYTES:
        raise ValueError('invalid feed size')
    import feedparser
    from urllib.parse import urlsplit
    feed = feedparser.parse(raw)
    if feed.bozo:
        raise ValueError('malformed feed')
    items = {}
    for entry in feed.entries[:100]:
        title = str(entry.get('title', '')).strip()[:500]
        link = str(entry.get('link', '')).strip()
        p = urlsplit(link)
        if not title or len(link)>2048 or p.scheme != 'https' or not p.hostname or p.username or p.password:
            continue
        key = sha256(link.encode()).hexdigest()
        items[key] = TrendItem(title, link, key)
    return list(items.values())

def draft(text: str, platform: str):
    if platform not in {'INSTAGRAM', 'TIKTOK', 'X', 'FACEBOOK', 'YOUTUBE'} or not text.strip() or len(text) > 10000:
        raise ValueError('invalid draft')
    return {'platform': platform, 'text': text, 'status': 'DRAFT', 'published': False}

