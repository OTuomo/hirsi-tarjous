# Kirjautuminen, paluuosoite, salasanan palautus ja kuskisivu (siirto Cloudflareen, 26.12.2026).
# Oikea supabase-js, mutta kaikki verkkokutsut mockattu: ei koske oikeaan kantaan eikä lähetä sähköpostia.
# Ajo repon juuresta:
#   npm i --prefix /tmp/sb @supabase/supabase-js@2
#   SUPABASE_JS=/tmp/sb/node_modules/@supabase/supabase-js/dist/umd/supabase.js python3 tests/kirjautuminen/test_kirjautuminen.py
# Jokainen testi ajetaan kahdessa osoitteessa: GitHub Pages (/hirsi-tarjous/orders/x.html) ja Cloudflare (/x, ilman .html-päätettä).
# Oikealla Cloudflaren työkalulla: npx wrangler pages dev orders --port 8788  ja  CF_BASE=http://localhost:8788/ (muuten testin oma palvelin jäljittelee sitä)
# Negatiivinen kontrolli: ORDERS_ROOT=<vanha orders-kansio>  (pitää kaatua)
import os, sys, re, json, time, base64, pathlib, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
SBJS = pathlib.Path(os.environ['SUPABASE_JS']).read_text(encoding='utf-8')
res = []
def check(n, c, info=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  <- ' + str(info)[:300]))

b64 = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip('=')
USER = {'id': 'u1', 'aud': 'authenticated', 'role': 'authenticated', 'email': 'testi@example.com', 'app_metadata': {}, 'user_metadata': {}, 'created_at': '2026-01-01T00:00:00Z'}
def jwt(): return f"{b64({'alg': 'HS256', 'typ': 'JWT'})}.{b64({'sub': 'u1', 'exp': int(time.time()) + 3600, 'role': 'authenticated'})}.x"
def session(): return {'access_token': jwt(), 'token_type': 'bearer', 'expires_in': 3600, 'expires_at': int(time.time()) + 3600, 'refresh_token': 'r1', 'user': USER}
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}

class CfLike(BaseHTTPRequestHandler):   # Cloudflare Pages: /x.html -> 308 /x, parametrit säilyvät
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlparse(self.path); name = u.path[1:]
        if name.endswith('.html'):
            self.send_response(308); self.send_header('Location', '/' + name[:-5] + ('?' + u.query if u.query else '')); self.send_header('Content-Length', '0'); self.end_headers(); return
        f = ROOT / (name if '.' in name else name + '.html'); ok = bool(name) and f.is_file()
        body = f.read_bytes() if ok else b'404'
        self.send_response(200 if ok else 404); self.send_header('Content-Type', {'.html': 'text/html', '.js': 'application/javascript', '.svg': 'image/svg+xml'}.get(f.suffix, 'text/plain') if ok else 'text/plain')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
CF_BASE = os.environ.get('CF_BASE')
if not CF_BASE:
    srv = ThreadingHTTPServer(('127.0.0.1', 0), CfLike); threading.Thread(target=srv.serve_forever, daemon=True).start()
    CF_BASE = f'http://localhost:{srv.server_port}/'

class Site:
    """cf=True: .html-osoite ohjautuu päätteettömään (kuten Cloudflare Pages)."""
    def __init__(self, cf):
        self.cf = cf; self.base = CF_BASE if cf else 'https://otuomo.test/hirsi-tarjous/orders/'
        self.log = []; self.put_error = None; self.external = []
    def url(self, page): return self.base + (re.sub(r'\.html', '', page, count=1) if self.cf else page)
    def route(self, r):
        rq = r.request; u = urlparse(rq.url)
        js = lambda o, st=200: r.fulfill(status=st, body=json.dumps(o), content_type='application/json', headers=CORS)
        if 'supabase-js' in rq.url: return r.fulfill(body=SBJS, content_type='application/javascript')
        if u.netloc.endswith('supabase.co'):
            if rq.method == 'OPTIONS': return js({})
            body = json.loads(rq.post_data or '{}') if rq.method in ('POST', 'PUT', 'PATCH') else None
            self.log.append((rq.method, u.path, parse_qs(u.query), body))
            if u.path == '/auth/v1/token':
                if body.get('password') == 'oikea-salasana': return js(session())
                return js({'code': 400, 'error_code': 'invalid_credentials', 'msg': 'Invalid login credentials'}, 400)
            if u.path == '/auth/v1/user' and rq.method == 'PUT':
                return js(self.put_error[1], self.put_error[0]) if self.put_error else js(USER)
            if u.path == '/auth/v1/user': return js(USER)
            if u.path == '/auth/v1/recover': return js({})
            return js([])
        if rq.url.startswith(self.base):
            if self.cf: return r.continue_()
            name = u.path[len(urlparse(self.base).path):]
            f = ROOT / (name if '.' in name else name + '.html')
            if f.is_file():
                t = {'.html': 'text/html', '.js': 'application/javascript', '.svg': 'image/svg+xml'}.get(f.suffix, 'text/plain')
                return r.fulfill(body=f.read_bytes(), content_type=t)
            return r.fulfill(status=404, body='404')
        if rq.is_navigation_request() and rq.frame.parent_frame is None: self.external.append(rq.url)
        if 'leaflet.js' in rq.url:
            return r.fulfill(body='''const _p=new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>'':_p,apply:()=>_p,construct:()=>_p});window.L=_p;''', content_type='application/javascript')
        return r.fulfill(status=200, body='', content_type='text/css')

with sync_playwright() as p:
    b = p.chromium.launch()
    for cf in (False, True):
        T = 'Cloudflare' if cf else 'GitHub'
        def fresh(mobile=False):
            s = Site(cf); ctx = b.new_context(viewport={'width': 390, 'height': 844} if mobile else {'width': 1200, 'height': 800})
            pg = ctx.new_page(); pg.set_default_timeout(6000); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
            ctx.route('**/*', s.route); return s, ctx, pg, errs
        def login(pg, pw='oikea-salasana'):
            pg.fill('#email', 'testi@example.com'); pg.fill('#password', pw); pg.click('#login-btn')
        def wait(pg, cond, ms=5000):
            for _ in range(ms // 100):
                if cond(): return True
                pg.wait_for_timeout(100)
            return False
        ends = lambda pg, s, page: pg.url == s.url(page)

        # 1. Tarjouslinkki uloskirjautuneena -> kirjautuminen -> SAMA tarjous
        s, ctx, pg, errs = fresh()
        pg.goto(s.url('tarjous.html') + '?id=abc-123&x=1'); pg.wait_for_selector('#login-form')
        check(f'{T}: kirjautumaton ohjautuu kirjautumiseen', '/login' in pg.url, pg.url)
        login(pg); wait(pg, lambda: '/tarjous' in pg.url and 'login' not in pg.url)
        check(f'{T}: kirjautumisen jälkeen sama tarjous (?id= ja muut parametrit säilyvät)', re.search(r'/tarjous(\.html)?\?id=abc-123&x=1$', pg.url), pg.url)
        pg.wait_for_timeout(500); check(f'{T}: ei jää kirjautumissilmukkaan', '/tarjous' in pg.url and 'login' not in pg.url, pg.url)
        # Jo kirjautunut avaa kirjautumissivun -> etusivulle
        pg.goto(s.url('login.html')); ok = wait(pg, lambda: '/tarjoukset' in pg.url)
        check(f'{T}: jo kirjautunut ohjautuu tarjouksiin', ok, pg.url)
        # Uloskirjautuminen
        pg.wait_for_selector('#auth-user-info button', state='attached'); pg.evaluate("() => document.querySelector('#auth-user-info button').click()")
        check(f'{T}: uloskirjautuminen vie kirjautumiseen', wait(pg, lambda: '/login' in pg.url), pg.url)
        ctx.close()

        # 2. Väärä salasana
        s, ctx, pg, errs = fresh(); pg.goto(s.url('login.html')); login(pg, 'vaara'); pg.wait_for_selector('#login-msg.error')
        check(f'{T}: väärä salasana -> selkeä virhe', 'Väärä sähköposti tai salasana' in pg.inner_text('#login-msg'))
        check(f'{T}: nappi toimii taas virheen jälkeen', pg.is_enabled('#login-btn')); ctx.close()

        # 3. ?next= vain oman kansion sivuihin
        for bad in ['https://paha.example/x', '//paha.example', '/\\\\paha.example', 'javascript:window.__xss=1', 'data:text/html,x', '../../muu/tarjous.html', 'login.html', 'http://otuomo.test@paha.example/', '']:
            s, ctx, pg, errs = fresh(); pg.goto(s.url('login.html') + '?next=' + quote(bad, safe='')); login(pg)
            ok = wait(pg, lambda: '/tarjoukset' in pg.url, 3000)
            check(f'{T}: next={bad!r} -> tarjoukset', ok and pg.url.startswith(s.base) and not s.external and not pg.evaluate('() => window.__xss'), (pg.url, s.external)); ctx.close()
        for good in ['varasto.html?tab=inv', 'varasto?tab=inv', 'print_quote.html?id=1&prices=1']:
            s, ctx, pg, errs = fresh(); pg.goto(s.url('login.html') + '?next=' + quote(good, safe='')); login(pg)
            want = good.split('?'); ok = wait(pg, lambda: want[0].replace('.html', '') in urlparse(pg.url).path and pg.url.endswith('?' + want[1]), 3000)
            check(f'{T}: next={good!r} hyväksytään', ok, pg.url); ctx.close()

        # 4. Palautuslinkin tilaus: osoite oikein molemmissa
        s, ctx, pg, errs = fresh(); pg.goto(s.url('login.html') + '?next=varasto.html'); pg.fill('#email', 'testi@example.com'); pg.click('#show-reset')
        check(f'{T}: palautusnäkymä aukeaa ja sähköposti siirtyy', pg.input_value('#reset-email') == 'testi@example.com')
        pg.click('#reset-btn'); pg.wait_for_selector('#reset-msg.success')
        rec = [x for x in s.log if x[1] == '/auth/v1/recover']
        check(f'{T}: palautuslinkki osoittaa kirjautumissivulle', len(rec) == 1 and rec[0][2].get('redirect_to') == [s.base + 'login.html'], rec)
        pg.click('#back-to-login'); check(f'{T}: takaisin kirjautumiseen', pg.is_visible('#login-form') and not pg.is_visible('#reset-form')); ctx.close()

        # 5. Palautuslinkistä tullaan -> uusi salasana, ei ohjausta ennen tallennusta
        x = session(); H = f"#access_token={x['access_token']}&expires_at={x['expires_at']}&expires_in=3600&refresh_token=r1&token_type=bearer&type=recovery"
        s, ctx, pg, errs = fresh(); pg.goto(s.url('login.html') + H); pg.wait_for_timeout(1500)
        check(f'{T}: palautuslinkki -> uuden salasanan lomake, ei ohjausta', '/login' in pg.url and pg.query_selector('#newpw-form') and pg.is_visible('#newpw-form') and not pg.is_visible('#login-form'), pg.url)
        if pg.query_selector('#newpw-form') and pg.is_visible('#newpw-form'):
            puts = lambda: [q for q in s.log if q[0] == 'PUT']
            pg.fill('#new-password', 'lyhyt'); pg.fill('#new-password2', 'lyhyt'); pg.click('#newpw-btn')
            check(f'{T}: alle 10 merkkiä hylätään', 'vähintään 10' in pg.inner_text('#newpw-msg') and not puts())
            pg.fill('#new-password', 'pitka-salasana-1'); pg.fill('#new-password2', 'pitka-salasana-2'); pg.click('#newpw-btn')
            check(f'{T}: eri salasanat hylätään', 'eivät ole samat' in pg.inner_text('#newpw-msg') and not puts())
            s.put_error = (422, {'code': 422, 'error_code': 'same_password', 'msg': 'New password should be different'})
            pg.fill('#new-password2', 'pitka-salasana-1'); pg.click('#newpw-btn'); wait(pg, lambda: 'sama kuin vanha' in pg.inner_text('#newpw-msg'))
            check(f'{T}: kannan virhe näkyy suomeksi, ei ohjausta', 'sama kuin vanha' in pg.inner_text('#newpw-msg') and '/login' in pg.url, pg.inner_text('#newpw-msg'))
            s.put_error = None; pg.click('#newpw-btn'); ok = wait(pg, lambda: '/tarjoukset' in pg.url)
            check(f'{T}: tallennus -> salasana kantaan ja tarjouksiin', ok and puts()[-1][3].get('password') == 'pitka-salasana-1', (pg.url, len(puts())))
        ctx.close()
        s, ctx, pg, errs = fresh(); pg.goto(s.url('login.html') + '#error=access_denied&error_code=otp_expired&error_description=x'); pg.wait_for_timeout(700)
        check(f'{T}: vanhentunut linkki -> ohje tilata uusi', 'vanhentunut' in pg.inner_text('#reset-msg') if pg.is_visible('#reset-form') else False); ctx.close()

        # 6. Kuskien sivu: sähköposti + salasana
        s, ctx, pg, errs = fresh(mobile=True); pg.goto(s.url('metsalog_kuskit.html')); pg.wait_for_selector('#pw-input')
        has = pg.query_selector('#email-input') is not None; check(f'{T}: kuskisivu kysyy sähköpostin', has)
        if has:
            btn = '#login-form button'; pg.click(btn); check(f'{T}: kuskisivu: tyhjä lomake ei lähde', 'Täytä' in pg.inner_text('#login-error') and not [q for q in s.log if q[1] == '/auth/v1/token'])
            pg.fill('#email-input', 'kuski@example.com'); pg.fill('#pw-input', 'vaara'); pg.click(btn)
            check(f'{T}: kuskisivu: väärä salasana -> virhe ja lomake takaisin', wait(pg, lambda: 'Väärä' in pg.inner_text('#login-error')) and pg.is_visible('#pw-input'))
            pg.fill('#pw-input', 'oikea-salasana'); pg.press('#pw-input', 'Enter')
            check(f'{T}: kuskisivu: oikea salasana avaa sivun', wait(pg, lambda: 'hidden' in (pg.get_attribute('#loading', 'class') or '')), errs)
            tok = [q for q in s.log if q[1] == '/auth/v1/token'][-1][3]
            check(f'{T}: kuskisivu lähettää syötetyn tunnuksen', tok.get('email') == 'kuski@example.com')
        ctx.close()

    # 7. Julkaistava kansio: ei viittauksia ulos eikä salasanoja, Cloudflaren tiedostot kunnossa
    files = [f for f in ROOT.iterdir() if f.suffix in ('.html', '.js')]
    txt = {f.name: f.read_text(encoding='utf-8') for f in files}
    check('ei viittauksia github.io-osoitteeseen', not [n for n, t in txt.items() if 'github.io' in t], [n for n, t in txt.items() if 'github.io' in t])
    check('ei viittauksia kansion ulkopuolelle', not [n for n, t in txt.items() if re.search(r'''(?:href|src)\s*=\s*["'`]\.\./|["'`]\.\./''', t)])
    check('ei kovakoodattua salasanaa', not [n for n, t in txt.items() if re.search(r'''(?:PASS|PASSWORD|SALASANA)\w*\s*[:=]\s*["'`][^"'`$]{4,}''', t, re.I)], [n for n, t in txt.items() if re.search(r'''(?:PASS|PASSWORD|SALASANA)\w*\s*[:=]\s*["'`][^"'`$]{4,}''', t, re.I)])
    check('ei service_role-avainta', not [n for n, t in txt.items() if 'service_role' in t or 'sb_secret' in t])
    links = {(n, m) for n, t in txt.items() for m in re.findall(r'''["'`/]([a-z_]+\.html)''', t)}
    check('kaikki sivulinkit osoittavat olemassa olevaan sivuun', not [l for l in links if not (ROOT / l[1]).exists()], [l for l in links if not (ROOT / l[1]).exists()])
    rd = lambda n: (ROOT / n).read_text(encoding='utf-8') if (ROOT / n).exists() else ''
    check('_redirects: juuri -> tarjoukset', rd('_redirects').split() == ['/', '/tarjoukset', '302'])
    check('_headers: noindex', rd('_headers') == '/*\n  X-Robots-Tag: noindex\n')
    check('404.html: linkki tarjouksiin', 'href="/tarjoukset"' in rd('404.html'))
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
