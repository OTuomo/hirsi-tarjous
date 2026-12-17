# Sivujen fetch-kutsut (/rest/v1/…) → muistinvarainen kanta. Ei koske oikeaan Supabaseen.
import json, re
from urllib.parse import urlparse, parse_qs
class Mock:
    def __init__(self, root, db=None):
        self.root, self.db, self.log, self.fail, self.delay = root, db or {}, [], None, 0   # fail = (status, body) kaikille kirjoituksille
        self.seq = 0
    def route(self, r):
        rq, url = r.request, r.request.url
        if 'supabase-js' in url: return r.fulfill(body='window.supabase={createClient:()=>({})};', content_type='application/javascript')
        if url.split('?')[0].endswith('auth-guard.js'): return r.fulfill(body='window._authReady=Promise.resolve();', content_type='application/javascript')
        if 'fonts.googleapis' in url or 'fonts.gstatic' in url: return r.fulfill(body='', content_type='text/css')
        if url.split('?')[0].endswith('okkonenlogopuu.svg'): return r.fulfill(body=(self.root / 'okkonenlogopuu.svg').read_bytes(), content_type='image/svg+xml')
        if url.startswith('http://t.local/orders/'):
            f = self.root / url.split('/orders/')[1].split('?')[0]
            if f.exists(): return r.fulfill(body=f.read_bytes(), content_type='text/html')
        if '/rest/v1/' in url:
            u = urlparse(url); table = u.path.split('/rest/v1/')[1]; qs = parse_qs(u.query)
            js = lambda o, st=200: r.fulfill(status=st, body=json.dumps(o), content_type='application/json', headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'})
            if rq.method == 'OPTIONS': return js({})
            if table == 'rpc/next_quote_number': return js('2026-200')
            if table.startswith('rpc/'): return js(None)
            rows = self.db.setdefault(table, [])
            m = [x for x in rows if all(str(x.get(k)) == v[0][3:] for k, v in qs.items() if v[0].startswith('eq.') and k != 'is_template')]
            if qs.get('is_template') == ['eq.true']: m = [x for x in m if x.get('is_template')]
            if rq.method == 'GET': return js(m)
            body = json.loads(rq.post_data or '{}'); self.log.append({'m': rq.method, 't': table, 'q': u.query, 'b': body})
            if self.fail: return js(self.fail[1], self.fail[0])
            ag = body.get('agreed_items')
            if ag is not None and not isinstance(ag, list): return js({'code': '23514', 'message': 'violates check constraint "quotes_agreed_items_check"'}, 400)
            if rq.method == 'POST':
                self.seq += 1; n = {'id': f'new{self.seq}', 'created_at': '2026-12-17T10:00:00+00:00', 'order_confirmed_on': None, 'agreed_items': None, **body}
                if table == 'quotes': self._trg(None, n)
                rows.append(n); return js([n], 201)
            if rq.method == 'PATCH':
                for x in m:
                    old = dict(x); x.update(body)
                    if table == 'quotes': self._trg(old, x)
                return js(m)
            if rq.method == 'DELETE': self.db[table] = [x for x in rows if x not in m]; return js([])
        return r.abort()
    TODAY = '2026-12-17'
    def _trg(self, old, new):   # = kannan triggeri quotes_order_confirmed_on
        O = ('ORDERED', 'COMPLETED')
        if not new.get('order_confirmed_on') and new.get('status') in O and not new.get('is_template') and new.get('sale_type') != 'myymala' and (old is None or old.get('status') not in O):
            new['order_confirmed_on'] = self.TODAY
    def writes(self, table='quotes'): return [x for x in self.log if x['t'] == table]
