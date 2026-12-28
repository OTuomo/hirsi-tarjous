# Yhteinen valikko nav.js (28.12.2026): sama sisältö joka sivulla, korostus, roolit, varalinkki. Oikea supabase-js + auth-guard, verkkokutsut mockattu.
# Ajo repon juuresta: SUPABASE_JS=... python3 tests/valikko/test_valikko.py   (asennus: tests/README.md). Kuvat joka sivun valikosta: tests/valikko/out/
import os, sys, re, json, time, base64, pathlib, datetime
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders'); OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
SBJS = pathlib.Path(os.environ['SUPABASE_JS']).read_text(encoding='utf-8'); BASE = 'https://t.test/orders/'
NOW = datetime.datetime(2026, 12, 28, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=2)))   # ma, ISO-viikko 53
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  <- ' + str(info)[:400]))
b64 = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip('=')
EXP = int(NOW.timestamp()) + 10 * 86400
USER = {'id': 'u1', 'aud': 'authenticated', 'role': 'authenticated', 'email': 'testi@example.com', 'app_metadata': {}, 'user_metadata': {}, 'created_at': '2026-01-01T00:00:00Z'}
SESSION = {'access_token': f"{b64({'alg': 'HS256'})}.{b64({'sub': 'u1', 'exp': EXP})}.x", 'token_type': 'bearer', 'expires_in': 864000, 'expires_at': EXP, 'refresh_token': 'r', 'user': USER}
QUOTES, TODOS = [], []
COUNTS = dict.fromkeys(['DRAFT', 'IN_PROGRESS', 'QUOTED', 'ORDERED', 'COMPLETED'], 0)
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Expose-Headers': '*'}
class S:
    def __init__(s, quotes=QUOTES, todos=TODOS, fail=()): s.quotes, s.todos, s.fail, s.log, s.no_nav = quotes, todos, fail, [], False
    def route(s, r):
        rq = r.request; u = urlparse(rq.url); qs = {k: v for k, v in parse_qs(u.query).items()}
        if 'supabase-js' in rq.url: return r.fulfill(body=SBJS, content_type='application/javascript')
        if '/rest/v1/' in u.path:
            if rq.method == 'OPTIONS': return r.fulfill(status=200, headers=CORS)
            t = u.path.split('/')[-1]; s.log.append((rq.method, t, qs)); kind = 'counts' if rq.method == 'HEAD' else t
            if kind in s.fail: return r.fulfill(status=500, body='{"message":"x"}', content_type='application/json', headers=CORS)
            if t.startswith('rpc'): return r.fulfill(body='null', content_type='application/json', headers=CORS)
            if rq.method == 'HEAD': return r.fulfill(status=200, headers={**CORS, 'Content-Range': f"0-0/{COUNTS.get(qs.get('status', ['eq.'])[0][3:], 0)}"})
            return r.fulfill(body=json.dumps({'quotes': s.quotes, 'todos': s.todos}.get(t, [])), content_type='application/json', headers=CORS)
        if rq.url.startswith(BASE):
            if s.no_nav and 'nav.js' in rq.url: return r.fulfill(status=404, body='')
            f = ROOT / u.path.split('/orders/')[1]; f = f if f.suffix else f.with_suffix('.html')   # Cloudflare: osoite ilman päätettä
            if f.is_file(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript', '.svg': 'image/svg+xml'}[f.suffix])
            return r.fulfill(status=404, body='404')
        if 'leaflet.js' in rq.url: return r.fulfill(body='const _p=new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>"":_p,apply:()=>_p,construct:()=>_p});window.L=_p;', content_type='application/javascript')
        return r.fulfill(body='', content_type='text/css')

PAGES = ['etusivu', 'asiakkaat', 'hinnasto', 'tarjoukset', 'tarjous', 'myymala', 'varasto', 'kalenteri', 'todo', 'laskutus', 'metsalog']
ALL = [p + '.html' for p in PAGES]
src = {f.name: f.read_text(encoding='utf-8') for f in ROOT.glob('*.html')}
ver = {f: re.findall(r'nav\.js\?v=(\d+)', s) for f, s in src.items() if 'nav.js' in s}
check('nav.js tasan kerran joka valikkosivulla, sama versionumero', sorted(ver) == sorted(ALL) and {tuple(v) for v in ver.values()} == {ver['etusivu.html'][0:1] and tuple(ver['etusivu.html'])} and all(len(v) == 1 for v in ver.values()), ver)
check('sivuilla ei omia valikkokopioita', all(len(re.findall(r'<a class="nav-item', s)) == (1 if f in ALL else 0) for f, s in src.items()))
nav = (ROOT / 'nav.js').read_text(encoding='utf-8'); hrefs = re.findall(r"href: '([^']+)'", nav)
check('valikon sivut ovat olemassa, ei tuplia', all((ROOT / h).exists() for h in hrefs) and len(set(hrefs)) == len(hrefs))
with sync_playwright() as p:
    b = p.chromium.launch()
    def open_(page, role=None, w=1280, h=900, no_nav=False):
        srv = S(); srv.no_nav = no_nav
        ctx = b.new_context(viewport={'width': w, 'height': h}, timezone_id='Europe/Helsinki', locale='fi-FI'); pg = ctx.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('dialog', lambda d: d.dismiss()); ctx.route('**/*', srv.route); pg.clock.install(time=NOW)
        ses = json.loads(json.dumps(SESSION)); ses['user']['app_metadata'] = {'app_role': role} if role else {}
        pg.add_init_script("localStorage.setItem('sb-iofjnoxvksbaqorqaydh-auth-token', " + json.dumps(json.dumps(ses)) + ")")
        pg.goto(BASE + page); pg.wait_for_timeout(700); return ctx, pg
    items = lambda pg: [a.get_attribute('href') for a in pg.query_selector_all('#navDropdown a')]
    cur = lambda pg: [a.get_attribute('href') for a in pg.query_selector_all('#navDropdown a.current')]
    office = [h for h in hrefs if h != 'metsalog_kuskit.html']
    for name in PAGES:
        for w, h in [(1280, 900), (390, 844)]:
            ctx, pg = open_(name + '.html', w=w, h=h); T = f'{name} {w}px'
            check(f'{T}: kaikki sivut valikossa', items(pg) == office, items(pg)); check(f'{T}: vain oma sivu korostettu', cur(pg) == [name + '.html'], cur(pg))
            check(f'{T}: valikko aluksi kiinni', not pg.is_visible('#navDropdown')); pg.click('.nav-menu-wrap button'); pg.wait_for_timeout(100)
            box = pg.query_selector('#navDropdown').bounding_box() if pg.is_visible('#navDropdown') else None
            top = box and pg.evaluate("""() => [...document.querySelectorAll('#navDropdown a')].every(a => { const r = a.getBoundingClientRect();
                return [r.left + 20, r.left + r.width / 2, r.right - 10].every(x => document.elementFromPoint(x, r.top + r.height / 2) === a); })""")
            check(f'{T}: aukeaa, mahtuu ruudulle, mikään ei peitä yhtään riviä', box and box['x'] >= 0 and box['x'] + box['width'] <= w and box['y'] + box['height'] <= h and top, box)
            pg.screenshot(path=str(OUT / f'{name}_{w}.png')); pg.keyboard.press('Escape'); pg.mouse.click(w - 5, h - 5); pg.wait_for_timeout(100)
            check(f'{T}: ulkopuolelta klikkaus sulkee', not pg.is_visible('#navDropdown')); ctx.close()
    for name in ['tarjoukset', 'kalenteri']:
        ctx, pg = open_(name); check(f'{name}: korostus toimii ilman .html-päätettä (Cloudflare)', cur(pg) == [name + '.html'], cur(pg)); ctx.close()
        ctx, pg = open_(name + '.html', no_nav=True); check(f'{name}: jos nav.js ei lataudu, Etusivu-linkki jää', items(pg) == ['etusivu.html'], items(pg)); ctx.close()
    # Roolit. auth-guard.js on tarjoukset-sivulla lopussa, kalenterissa alussa -> molemmat
    for name in ['tarjoukset', 'kalenteri']:
        for role, want in [('worker', ['etusivu.html', 'varasto.html', 'kalenteri.html', 'todo.html']), ('driver', ['metsalog_kuskit.html']), ('office', office), ('tuntematon', [])]:
            ctx, pg = open_(name + '.html', role=role); check(f'{name}: rooli {role}', items(pg) == want, items(pg)); ctx.close()
    ctx, pg = open_('etusivu.html'); L = [a.get_attribute('href') for a in pg.query_selector_all('#links a')]
    check('etusivun Muut sivut samasta listasta', L == [h for h in office if h not in ('etusivu.html', 'tarjous.html', 'myymala.html', 'kalenteri.html', 'varasto.html')], L); ctx.close()
    ctx, pg = open_('etusivu.html', role='worker'); L = [a.get_attribute('href') for a in pg.query_selector_all('#links a')]; check('etusivu: työntekijän Muut sivut', L == ['todo.html'], L); ctx.close()
    ctx, pg = open_('etusivu.html', no_nav=True); check('etusivu ilman nav.js:ää: linkit ja sisältö toimivat', len(pg.query_selector_all('#links a')) == 6 and 'Ladataan' not in pg.inner_text('main') and not pg.errs, pg.errs); ctx.close()
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
