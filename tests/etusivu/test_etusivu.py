# Etusivu (28.12.2026). Oikea supabase-js + auth-guard, verkkokutsut mockattu: ei koske oikeaan kantaan. Data on keksittyä.
# Ajo repon juuresta: SUPABASE_JS=/tmp/sb/node_modules/@supabase/supabase-js/dist/umd/supabase.js python3 tests/etusivu/test_etusivu.py   (asennus: tests/README.md)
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
ms = lambda *a: [{'milestone_type': t, 'target_week': w, 'is_done': d} for t, w, d in a]
def q(i, name, week=None, st='ORDERED', m=(), typ=None): return {'id': f'id{i}', 'quote_number': f'2026-{900 + i}', 'status': st, 'delivery_week': week, 'delivery_type': typ, 'customers': {'name': name} if name else None, 'order_milestones': list(m)}
QUOTES = [
    q(1, 'Mäkinen Testi', '2027-3', m=ms(('piirustukset', '2026-50', False), ('ikkuna_ovi', '2027-01', False), ('puuosat', '2027-02', True), ('tuotanto', None, False)), typ='hirsitoimitus'),
    q(2, 'Loma-asunnot Esimerkki ja Kumppanit Oy', '2027-10', m=ms(('piirustukset', '2027-04', False), ('puuosat', '2027-06', False))),
    q(3, 'Virtanen <img src=x onerror=window.__xss=1>', '2027-15'), q(4, 'Myöhäinen Malli', '2026-51', typ='valmistoimitus'),
    q(5, 'Valmis Välivaihe', '2027-16', m=ms(('tuotanto', '2027-10', True))), q(6, 'Åkerblom Testi'), q(7, 'Korhonen Testi'), q(8, None), q(9, 'Outo Viikko', 'viikko 5'),
    q(20, 'Toimitettu Tuote', '2027-01', st='COMPLETED', m=ms(('tuotanto', '2027-01', False)))]
TODOS = [{'id': f't{i}', 'title': t, 'due_date': d, 'is_shared': True, 'user_id': None} for i, (t, d) in enumerate([('Ilman päivää', None), ('Tuleva', '2027-01-08'), ('Vanha', '2026-05-10'), ('Tämän päivän', '2026-12-28')])]
COUNTS = {'DRAFT': 41, 'IN_PROGRESS': 1, 'QUOTED': 26, 'ORDERED': 9, 'COMPLETED': 54}
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Expose-Headers': '*'}
class S:
    def __init__(s, quotes=QUOTES, todos=TODOS, fail=()): s.quotes, s.todos, s.fail, s.log = quotes, todos, fail, []
    def route(s, r):
        rq = r.request; u = urlparse(rq.url); qs = {k: v for k, v in parse_qs(u.query).items()}
        if 'supabase-js' in rq.url: return r.fulfill(body=SBJS, content_type='application/javascript')
        if '/rest/v1/' in u.path:
            if rq.method == 'OPTIONS': return r.fulfill(status=200, headers=CORS)
            t = u.path.split('/')[-1]; s.log.append((rq.method, t, qs)); kind = 'counts' if rq.method == 'HEAD' else t
            if kind in s.fail: return r.fulfill(status=500, body='{"message":"x"}', content_type='application/json', headers=CORS)
            if rq.method == 'HEAD': return r.fulfill(status=200, headers={**CORS, 'Content-Range': f"0-0/{COUNTS[qs['status'][0][3:]]}"})
            return r.fulfill(body=json.dumps({'quotes': s.quotes, 'todos': s.todos}.get(t, [])), content_type='application/json', headers=CORS)
        if rq.url.startswith(BASE):
            f = ROOT / u.path.split('/orders/')[1]
            if f.is_file(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript', '.svg': 'image/svg+xml'}[f.suffix])
            return r.fulfill(status=404, body='404')
        return r.fulfill(body='', content_type='text/css')
with sync_playwright() as p:
    b = p.chromium.launch()
    def open_(srv, w=1280, h=900, page='etusivu.html'):
        ctx = b.new_context(viewport={'width': w, 'height': h}, timezone_id='Europe/Helsinki', locale='fi-FI'); pg = ctx.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e))); ctx.route('**/*', srv.route); pg.clock.install(time=NOW)
        pg.add_init_script("localStorage.setItem('sb-iofjnoxvksbaqorqaydh-auth-token', " + json.dumps(json.dumps(SESSION)) + ")")
        pg.goto(BASE + page); pg.wait_for_timeout(900); return ctx, pg
    srv = S(); ctx, pg = open_(srv); T = lambda sel: pg.inner_text(sel)
    check('päivä ja viikko 53', T('#today').replace('\n', ' ') == 'Maanantai 28.12.2026vko 53' or T('#today') == 'Maanantai 28.12.2026 vko 53', T('#today'))
    check('pikanapit oikeassa järjestyksessä', [a.get_attribute('href') for a in pg.query_selector_all('.quick a')] == ['tarjous.html', 'myymala.html', 'kalenteri.html', 'varasto.html'])
    rows = [x.inner_text() for x in pg.query_selector_all('#orders .order')]
    check('tilaukset toimitusviikon mukaan (vuosi mukana), valmiit eivät mukana', [re.search(r'2026-9\d\d', x)[0] for x in rows] == ['2026-904', '2026-901', '2026-902', '2026-903', '2026-905'], rows)
    check('viikko ja päivät', 'vko 3/2027' in rows[1] and '18.–24.1.' in rows[1], rows[1])
    check('mennyt toimitusviikko näkyy', 'Toimitusviikko on mennyt' in rows[0] and pg.query_selector('#orders .order:first-child .wk.late') is not None, rows[0])
    ch = pg.query_selector_all('#orders .order:nth-child(2) .chip'); chips = [c.inner_text() for c in ch]
    check('välivaiheet: vain tekemättömät, viikon mukaan, ilman viikkoa viimeisenä', [c.split(' ', 1)[1] for c in chips] == ['Piirustukset vko 50', 'Ikkuna/ovi vko 1', 'Tuotanto'], chips)
    check('mennyt välivaihe punaisella, tuleva ei (vuodenvaihde)', ['late' in c.get_attribute('class') for c in ch] == [True, False, False])
    check('kaikki välivaiheet tehty / ei välivaiheita', 'Välivaiheet tehty' in rows[4] and 'Ei välivaiheita' in rows[3])
    nw = [a.inner_text().split('\n')[0] for a in pg.query_selector_all('.nw a')]
    check('ilman viikkoa: aakkosissa, virheellinen viikko mukana, asiakas puuttuu', nw == ['Ei asiakasta', 'Korhonen Testi', 'Outo Viikko', 'Åkerblom Testi'] and T('.noweek summary').split()[-1] == '4', nw)
    check('lukumäärä otsikossa', T('#ordersN').strip() == '9'); check('linkki avaa tarjouksen', pg.get_attribute('#orders .order:nth-child(2)', 'href') == 'tarjous.html?id=id1')
    wk = [x.inner_text() for x in pg.query_selector_all('#weeks .week')]
    check('4 viikkoa vuodenvaihteen yli: 53, 1, 2, 3', [re.match(r'vko (\d+)', x)[1] for x in wk] == ['53', '1', '2', '3'] and '28.12.–3.1.' in wk[0] and 'tämä viikko' in wk[0], wk)
    check('viikko 1: valmis toimitus + välivaihe; valmiin tilauksen välivaihe ei', 'Toimitettu Tuote · Toimitus (valmis)' in wk[1] and 'Mäkinen Testi · Ikkuna/ovi' in wk[1] and 'Tuotanto' not in wk[1], wk[1])
    check('viikko 2: tehty välivaihe ei näy', 'Ei toimituksia' in wk[2]); check('viikko 3: toimitus', 'Mäkinen Testi · Toimitus' in wk[3])
    tk = [x.inner_text().replace('\n', ' ') for x in pg.query_selector_all('#tasks .task')]
    check('tehtävät päivän mukaan, tänään, vuosi, ilman päivää viimeisenä', tk == ['Vanha 10.5.', 'Tämän päivän tänään', 'Tuleva 8.1.2027', 'Ilman päivää'], tk)
    check('vain mennyt tehtävä punaisella', len(pg.query_selector_all('#tasks .d.late')) == 1)
    cn = [x.inner_text().replace('\n', ' ') for x in pg.query_selector_all('#counts a')]
    check('luvut tiloittain', cn == ['41 Luonnos', '1 Kesken', '26 Tarjottu', '9 Tilattu', '54 Valmis'], cn)
    check('ei euroja näkyvissä', '€' not in pg.inner_text('body')); check('summia ei edes haeta', not re.search(r'total|amount|price|invoice', json.dumps([x[2].get('select') for x in srv.log]) + ' '.join(x[1] for x in srv.log)), srv.log)
    hd = {x[2]['status'][0]: x[2].get('or') for x in srv.log if x[0] == 'HEAD'}
    check('Valmis-luku ilman kassaan maksettuja myymäläostoksia, muut luvut rajaamatta', hd == {'eq.DRAFT': None, 'eq.IN_PROGRESS': None, 'eq.QUOTED': None, 'eq.ORDERED': None, 'eq.COMPLETED': ['(sale_type.is.null,sale_type.neq.myymala,requires_invoice.eq.true)']}, hd)
    check('poistetut ja mallit pois kaikista tarjoushauista', all(x[2].get('deleted_at') == ['is.null'] and x[2].get('is_template') == ['not.is.true'] for x in srv.log if x[1] == 'quotes'))
    td = [x for x in srv.log if x[1] == 'todos'][0][2]; check('tehtävät: avoimet, yhteiset tai omat', td['is_done'] == ['eq.false'] and td['or'] == ['(is_shared.eq.true,user_id.eq.u1)'], td)
    check('asiakkaan nimi ei aja koodia', not pg.evaluate('() => window.__xss') and 'onerror' in pg.inner_text('#orders')); check('ei JS-virheitä', not pg.errs, pg.errs)
    links = [a.get_attribute('href').split('?')[0] for a in pg.query_selector_all('a')]; check('kaikki linkit olemassa oleviin sivuihin', all((ROOT / l).exists() for l in links))
    n = len(srv.log); pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(300); a = len(srv.log)
    pg.clock.fast_forward(8 * 3600 * 1000 * 2); pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(500)
    check('päivittyy, kun yön yli auki olleeseen välilehteen palataan (ei heti uudestaan)', a == n and len(srv.log) > a and 'Tiistai 29.12.' in T('#today'), (n, a, len(srv.log), T('#today')))
    pg.click('#counts a:nth-child(4)'); pg.wait_for_timeout(600)
    check('luvusta aukeaa rajattu lista', pg.url.endswith('tarjoukset.html?tila=ordered') and 'active' in pg.get_attribute('.fbtn[data-filter="ordered"]', 'class') and pg.get_attribute('.fbtn[data-filter="active"]', 'class') == 'fbtn', pg.url); ctx.close()
    ctx, pg = open_(S(), page='tarjoukset.html?tila=roskaa'); check('tarjoukset: tuntematon ?tila= -> aktiiviset', 'active' in pg.get_attribute('.fbtn[data-filter="active"]', 'class').split()); ctx.close()
    # Virheet
    for bad, sel, ok in [('quotes', '#orders', '#tasks .task'), ('todos', '#tasks', '#orders .order'), ('counts', '#counts', '#orders .order')]:
        ctx, pg = open_(S(fail=(bad,))); check(f'virhe ({bad}): ilmoitus, muut osiot toimivat', 'Lataus epäonnistui' in pg.inner_text(sel) and pg.query_selector(ok)); ctx.close()
    ctx, pg = open_(S(quotes=[], todos=[])); check('tyhjä kanta', 'Ei avoimia tilauksia' in pg.inner_text('#orders') and 'Ei avoimia tehtäviä' in pg.inner_text('#tasks') and not pg.errs); ctx.close()
    ctx, pg = open_(S(todos=[{'id': str(i), 'title': f'Tehtävä {i}', 'due_date': None, 'is_shared': True, 'user_id': None} for i in range(11)])); check('pitkä tehtävälista: 8 + "+ 3 muuta"', '+ 3 muuta' in pg.inner_text('#tasks') and len(pg.query_selector_all('#tasks .task')) == 9); ctx.close()
    # Koot
    for w, h in [(1280, 900), (820, 1100), (390, 844), (360, 740)]:
        ctx, pg = open_(S(), w, h); over = pg.evaluate('() => document.documentElement.scrollWidth - innerWidth'); check(f'{w}px: ei sivuttaisvieritystä', over <= 0, over)
        if w <= 390: check(f'{w}px: "viikko puuttuu" -lista kiinni', pg.get_attribute('.noweek', 'open') is None)
        pg.screenshot(path=str(OUT / f'etusivu_{w}.png'), full_page=True); ctx.close()
    # Valikko: Etusivu joka sivulla
    for f in ['asiakkaat', 'hinnasto', 'kalenteri', 'laskutus', 'metsalog', 'myymala', 'tarjoukset', 'tarjous', 'todo', 'varasto']:
        check(f'{f}: nav.js käytössä', 'src="nav.js?v=' in (ROOT / f'{f}.html').read_text(encoding='utf-8'))
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
