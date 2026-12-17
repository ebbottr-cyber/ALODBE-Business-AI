"""Read-only Trendyol domestic V2 seller catalog, one explicitly requested page."""
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
import re

import httpx
from .catalog import Observation, MAX_ROWS

BASE = 'https://apigw.trendyol.com'
MAX_RESPONSE = 2*1024*1024


class SourceError(RuntimeError):
    pass


class TrendyolReader:
    def __init__(self, seller, key, secret, *, transport=None):
        if not re.fullmatch(r'[0-9]{1,20}',seller) or not key or not secret:
            raise ValueError('seller configuration invalid')
        self.seller,self._key,self._secret = seller,key,secret
        self._transport=transport

    @classmethod
    def from_env(cls):
        if os.environ.get('ALODBE_TRENDYOL_READ_ENABLED') != '1':
            return None
        return cls(*(os.environ.get('ALODBE_TRENDYOL_'+k,'') for k in ('SELLER_ID','API_KEY','API_SECRET')))

    async def page(self,page=0,size=20):
        if type(page) is not int or type(size) is not int or not 1<=size<=100 or not 0<=page or (page+1)*size>10000:
            raise ValueError('page bounds')
        url = f'{BASE}/integration/product/sellers/{self.seller}/products/approved'
        try:
            async with asyncio.timeout(35):
                async with httpx.AsyncClient(transport=self._transport,trust_env=False,
                   follow_redirects=False,timeout=httpx.Timeout(15,connect=5),
                   auth=(self._key,self._secret),headers={'User-Agent':f'{self.seller} - SelfIntegration',
                       'Accept':'application/json','storeFrontCode':'TR'}) as client:
                    async with client.stream('GET',url,params={'page':page,'size':size}) as response:
                        if response.status_code!=200:
                            raise SourceError(f'TRENDYOL_HTTP_{response.status_code}')
                        raw=bytearray()
                        async for chunk in response.aiter_bytes():
                            if len(raw)+len(chunk)>MAX_RESPONSE:
                                raise SourceError('TRENDYOL_RESPONSE_LIMIT')
                            raw.extend(chunk)
            payload=json.loads(raw,parse_float=Decimal)
            return self.parse(payload,datetime.now(timezone.utc),page,size)
        except SourceError:
            raise
        except (httpx.HTTPError,TimeoutError,ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
            raise SourceError('TRENDYOL_READ_FAILED') from exc

    def parse(self,payload,observed,page,size):
        data=payload['content']
        total=payload['totalPages']
        if (not isinstance(data,list) or len(data)>size or type(total) is not int
            or total<0 or payload['page']!=page):
            raise ValueError('unexpected API page')
        rows,skipped,seen=[],0,set()
        for p in data:
            for v in p['variants']:
                if len(seen)>=MAX_ROWS:
                    raise ValueError('variant limit')
                identity=v['barcode']
                if not isinstance(identity,str) or identity in seen:
                    raise ValueError('ambiguous variant')
                seen.add(identity)
                if str(v['supplierId']) != self.seller:
                    raise ValueError('unexpected seller')
                # Price seen by customer is the comparable price, not listPrice/salePrice.
                # Do not represent an unavailable/archived item as a live offer.
                if (v.get('onSale') is not True or v.get('archived') is not False
                    or v.get('locked') is not False or v.get('blacklisted') is not False):
                    skipped+=1;continue
                stock=v.get('stock',{}).get('quantity')
                price=v.get('price',{}).get('priceSeenByCustomer')
                if stock is None or price is None:
                    skipped+=1;continue
                rows.append(Observation(market='TRENDYOL',seller=self.seller,product_code=identity,
                    title=p['title'],customer_price_try=price,observed_at=observed,
                    source='Trendyol approved V2 / own seller catalog',stock=stock,scope='OWN_SELLER_API'))
        return rows, {'page':page,'size':size,'total_pages':total,
                    'skipped_unavailable_or_missing':skipped,'scope':'OWN_SELLER_API',
                    'coverage':'ONE_PAGE_ONLY','more_pages':page+1<total}
