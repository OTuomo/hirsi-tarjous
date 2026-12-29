# Epäonnistunut tallennus tai poisto ei saa näyttää onnistuneelta (todo, laskutus, metsälogit, tarjouslista). Mock, ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/opastus/test_hiljaiset_virheet.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
import json
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import quote
from mock_rest import Mock
MOCK = (HERE / 'mock-js.js').read_text()
AUTH = "window._authReady = Promise.resolve(); window._currentUser = {id:'u1'}; window._supabaseClient = window.supabase.createClient();"
ERR = {'error': {'message': 'TypeError: Failed to fetch', 'code': ''}, 'status': 0}; TYHJA = {'error': None, 'status': 200}
DB = {'todos': [{'id': 't1', 'title': 'Testitehtävä', 'due_date': '2026-12-29', 'due_week': '2026-53', 'priority': 'normal', 'is_shared': True, 'is_done': False, 'user_id': 'u1'}],
      'checklists': [{'id': 'l1', 'name': 'Lista', 'is_shared': True, 'user_id': 'u1', 'checklist_items': [{'id': 'c1', 'text': 'Kohta', 'is_done': False, 'sort_order': 0}]}],
      'checklist_items': [{'id': 'c1'}],
      'quotes': [{'id': 'q1', 'quote_number': '2026-1', 'total_gross': 1000, 'status': 'ORDERED', 'delivery_week': '2026-53', 'customers': {'name': 'Testi Oy'}}],
      'invoice_items': [{'id': f'i{i}', 'quote_id': 'q1', 'name': f'Erä {i}', 'percent': 30, 'amount': 300, 'status': 'odottaa', 'sort_order': i} for i in (1, 2)],
      'forest_spots': [{'id': 's1', 'kauppa_numero': '7', 'nimi': 'Testikasa', 'tila': 'odottaa', 'lat': 64.0, 'lng': 26.0, 'forest_spot_items': [{'id': 'fi1', 'puulaji': 'Kuusi', 'maara_m3': 3}]}]}
b = None
def new(page, vp=VIEWS[0][1]):
    ctx = b.new_context(viewport=vp); ctx.set_default_timeout(4000); pg = ctx.new_page(); pg.errs = []; pg.dlg = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('dialog', lambda d: (pg.dlg.append(d.message), d.accept()))
    def route(r):
        u = r.request.url.split('?')[0]
        if 'supabase-js' in u: return r.fulfill(body=MOCK, content_type='application/javascript')
        if u.endswith('auth-guard.js'): return r.fulfill(body=AUTH, content_type='application/javascript')
        if u.startswith('http://t.local/orders/') and (ROOT / u.split('/orders/')[1]).is_file():
            f = ROOT / u.split('/orders/')[1]; return r.fulfill(body=f.read_bytes(), content_type={'.js': 'application/javascript', '.svg': 'image/svg+xml'}.get(f.suffix, 'text/html; charset=utf-8'))
        return r.fulfill(body='', content_type='text/css' if 'css' in r.request.url else 'application/javascript')
    ctx.route('**/*', route); pg.add_init_script(f'window.__DB = {json.dumps(DB)};'); pg._ctx = ctx
    pg.goto('http://t.local/orders/' + page); pg.wait_for_timeout(500); return pg
def fail(pg, key, v): pg.evaluate("([k, v]) => { window.__FAIL = k ? { [k]: v } : {}; window.__LOG.length = 0; const t = document.getElementById('toast'); if (t) t.textContent = ''; }", [key, v])
T = lambda pg: pg.inner_text('#toast')
with sync_playwright() as p:
    b = p.chromium.launch()
    def todo():
        for v, nimi, want in ((ERR, 'verkkokatko', 'Verkkoyhteys'), (TYHJA, 'tyhjä vastaus', 'ei onnistunut')):
            pg = new('todo.html')
            for call, key, sel, mika in (("deleteTodo('t1')", 'todos.delete', 'Testitehtävä', 'tehtävän poisto'), ("deleteCI('l1','c1')", 'checklist_items.delete', 'Kohta', 'kohdan poisto'), ("deleteCL('l1')", 'checklists.delete', 'Lista', 'listan poisto')):
                fail(pg, key, v); pg.evaluate(call); pg.wait_for_timeout(150)
                check(f'todo [{nimi}] {mika}: virhe näkyy, rivi jää', want in T(pg) and sel in pg.evaluate('[...document.querySelectorAll("#omatListat, #yhteisListat, main, .page, body > div")].map(e => e.textContent).join()') and 'oistettu' not in T(pg), T(pg))
            fail(pg, 'todos.update', v); cb = pg.locator('input[type=checkbox]:not(#showDone):not(#fShared)').first; cb.click(); pg.wait_for_timeout(150)
            check(f'todo [{nimi}] tehty-rasti: virhe, rasti palautuu', want in T(pg) and not cb.is_checked() and pg.evaluate('todos[0].is_done') is False, T(pg))
            fail(pg, 'checklist_items.update', v); pg.evaluate("toggleCI('l1','c1',true)"); pg.wait_for_timeout(150)
            check(f'todo [{nimi}] listan rasti: virhe, tila ennallaan', want in T(pg) and pg.evaluate('checklists[0].items[0].done') is False, T(pg))
            check('todo: ei JS-virheitä', not pg.errs, pg.errs); pg._ctx.close()
        pg = new('todo.html'); fail(pg, None, None); pg.evaluate("deleteCI('l1','c1')"); pg.wait_for_timeout(150); pg.evaluate("deleteTodo('t1')"); pg.wait_for_timeout(150)
        check('todo onnistuu: poistuu ja ilmoitetaan', T(pg) == 'Poistettu' and pg.evaluate('todos.length') == 0 and 'Testitehtävä' not in pg.evaluate("document.getElementById('listYhteiset').textContent") and pg.evaluate('checklists[0].items.length') == 0, [T(pg), pg.evaluate('[todos.length, checklists[0].items.length]'), pg.errs]); pg._ctx.close()
    run('todo', todo)
    def lask():
        S = "invoiceItems['q1'].map(i => i.status).join()"
        sent = "activeQuoteId = 'q1'; activeSentItemId = 'i1'; document.getElementById('sentDate').value = '2026-12-29'; saveSent()"
        paid = "activeQuoteId = 'q1'; activePaidItemId = 'i1'; document.getElementById('paidDate').value = '2026-12-29'; savePaid()"
        for call, mika in ((sent, 'lähetetty'), (paid, 'maksettu'), ("activeQuoteId = 'q1'; resetStatus('i1')", 'palautus'), ("activeQuoteId = 'q1'; markAllSent()", 'kaikki lähetetyksi')):
            pg = new('laskutus.html'); fail(pg, 'invoice_items.update', TYHJA); pg.evaluate(call); pg.wait_for_timeout(200)
            check(f'laskutus {mika}: tyhjä vastaus = virhe, tila ennallaan', 'Muutosta ei tallennettu' in T(pg) and pg.evaluate(S) == 'odottaa,odottaa', [T(pg), pg.evaluate(S)])
            check(f'laskutus {mika}: ei muistutusta epäonnistuneesta', not [x for x in pg.evaluate('__LOG') if x['t'] == 'todos']); pg._ctx.close()
        for call, mika, want in ((sent, 'lähetetty', 'lahetetty,odottaa'), ("activeQuoteId = 'q1'; markAllSent()", 'kaikki', 'lahetetty,lahetetty')):
            pg = new('laskutus.html'); fail(pg, 'todos.insert', ERR); pg.evaluate(call); pg.wait_for_timeout(300)
            check(f'laskutus {mika}: muistutuksen virhe kerrotaan, lasku merkitty', 'muistutusta ei saatu' in T(pg) and pg.evaluate(S) == want, [T(pg), pg.evaluate(S)]); pg._ctx.close()
            pg = new('laskutus.html'); fail(pg, None, None); pg.evaluate(call); pg.wait_for_timeout(300)
            check(f'laskutus {mika}: onnistuu', 'lähetetyksi!' in T(pg) and pg.evaluate(S) == want and not pg.errs, [T(pg), pg.errs]); pg._ctx.close()
    run('laskutus', lask)
    def metsa(page):
        W = lambda pg: [(x['t'], x['op']) for x in pg.evaluate('__LOG')]
        pg = new(page); pg.evaluate("editingId = 's1'; itemRows = [{ puulaji: 'Kuusi', maara_m3: 3 }]"); fail(pg, 'forest_spot_items.delete', ERR); pg.evaluate('saveSpot()'); pg.wait_for_timeout(200)
        check(f'{page}: puulajien poisto epäonnistuu → ei lisätä kaksoiskappaleita', ('forest_spot_items', 'insert') not in W(pg) and any('puukasa tallentui' in d for d in pg.dlg), [W(pg), pg.dlg]); pg._ctx.close()
        pg = new(page); pg.evaluate("editingId = 's1'"); fail(pg, 'forest_spots.delete', ERR); pg.evaluate('deleteSpot()'); pg.wait_for_timeout(200)
        check(f'{page}: kasan poisto epäonnistuu → puulajeja ei ole poistettu', ('forest_spot_items', 'delete') not in W(pg) and any('Verkkoyhteys' in d for d in pg.dlg), [W(pg), pg.dlg]); pg._ctx.close()
        pg = new(page); pg.evaluate("editingId = 's1'; itemRows = [{ puulaji: 'Kuusi', maara_m3: 3 }]"); fail(pg, None, None); pg.evaluate('saveSpot()'); pg.wait_for_timeout(200)
        check(f'{page}: tallennus onnistuu ennallaan', W(pg) == [('forest_spots', 'update'), ('forest_spot_items', 'delete'), ('forest_spot_items', 'insert')] and not pg.dlg and not pg.errs, [W(pg), pg.dlg, pg.errs]); pg._ctx.close()
    for page in ('metsalog.html', 'metsalog_kuskit.html'): run(page, lambda: metsa(page))
    def lista(tag, vp):
        ctx = b.new_context(viewport=vp); ctx.set_default_timeout(4000); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        m = Mock(ROOT, {'quotes': [quote()], 'customers': []}); st = {'bad': True}
        def route(r):
            if r.request.url.split('?')[0].endswith('auth-guard.js'): return r.fulfill(body="window._authReady=Promise.resolve(); window._supabaseClient={auth:{getSession:async()=>({data:{session:null}})}};", content_type='application/javascript')
            if st['bad'] and '/rest/v1/quotes' in r.request.url and r.request.method == 'GET': return r.fulfill(status=500, body='{"message":"boom internal"}', content_type='application/json', headers={'Access-Control-Allow-Origin': '*'})
            return m.route(r)
        ctx.route('**/*', route); pg.goto('http://t.local/orders/tarjoukset.html'); pg.wait_for_timeout(500); t = pg.inner_text('body')
        check(f'tarjoukset {tag}: latausvirhe näkyy, ei "Ei tarjouksia valituilla"', 'Tarjouksia ei saatu ladattua' in t and 'boom' not in t and 'Ei tarjouksia valituilla' not in t, t[:400])
        pg.screenshot(path=str(OUT / f'latausvirhe_{tag}.png')); st['bad'] = False; pg.click('#loadError button'); pg.wait_for_timeout(500)
        check(f'tarjoukset {tag}: uusi yritys lataa listan', not pg.is_visible('#loadError') and pg.evaluate('allQuotes.length') == 1 and not errs, errs)
        check(f'tarjoukset {tag}: sivu ei ole ruutua leveämpi', pg.evaluate('document.documentElement.scrollWidth') <= vp['width'], pg.evaluate('document.documentElement.scrollWidth')); ctx.close()
    for tag, vp in VIEWS: run('tarjoukset ' + tag, lambda: lista(tag, vp))
    b.close()
done()
