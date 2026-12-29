# Virheet suomeksi: kalenteri, todo, laskutus, tarjoukset, metsalog, metsalog_kuskit. Pakotetut virheet mockilla, ei oikeaa kantaa.
# Ajo repon juuresta: python3 tests/opastus/test_virheet.py    (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders>)
import json
from playwright.sync_api import sync_playwright
from yhteinen import *
from fixtures import quote
from mock_rest import Mock

NET = 'Verkkoyhteys ei toimi. Tarkista yhteys ja yritä uudelleen.'
OIK = 'Ei oikeutta. Kirjaudu ulos ja sisään ja yritä uudelleen.'
muu = lambda m: m + ' epäonnistui. Yritä uudelleen.'
def E(kind):
    return {'net': {'error': {'message': 'TypeError: Failed to fetch', 'code': ''}, 'status': 0},
            'rls': {'error': {'message': 'new row violates row-level security policy', 'code': '42501'}, 'status': 403},
            'jwt': {'error': {'message': 'JWT expired', 'code': 'PGRST301'}, 'status': 401},
            'muu': {'error': {'message': 'duplicate key value violates unique constraint', 'code': '23505'}, 'status': 409}}[kind]
ENGLISH = ('Failed to fetch', 'violates', 'JWT expired', 'duplicate key', 'denied', 'TypeError', 'Timeout expired')
MOCK = (HERE / 'mock-js.js').read_text()
AUTH = "window._authReady = Promise.resolve(); window._currentUser = {id:'u1'}; window._supabaseClient = window.supabase.createClient();"
TODO = {'id': 't1', 'title': 'Testitehtävä', 'notes': None, 'due_date': '2026-12-29', 'due_week': '2026-53', 'due_time': None, 'priority': 'normal', 'is_shared': True, 'is_done': False, 'user_id': 'u1'}
DB = {'todos': [TODO], 'checklists': [{'id': 'l1', 'name': 'Lista', 'is_shared': True, 'user_id': 'u1', 'checklist_items': []}],
      'quotes': [{'id': 'q1', 'quote_number': '2026-1', 'total_gross': 1000, 'status': 'ORDERED', 'delivery_week': '2026-53', 'customers': {'name': 'Testi Oy'}}],
      'invoice_items': [{'id': f'i{i}', 'quote_id': 'q1', 'name': f'Erä {i}', 'percent': 30, 'amount': 300, 'status': s, 'sort_order': i} for i, s in ((1, 'odottaa'), (2, 'odottaa'), (3, 'lahetetty'))],
      'forest_spots': [{'id': 's1', 'kauppa_numero': '7', 'nimi': 'Testikasa', 'tila': 'odottaa', 'lat': 64.0, 'lng': 26.0, 'forest_spot_items': []}]}
b = None
def new(page, vp=VIEWS[0][1], fail=None, extra=''):
    ctx = b.new_context(viewport=vp); ctx.set_default_timeout(4000); pg = ctx.new_page(); pg.errs = []; pg.dlg = []; pg.con = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and pg.con.append(m.text))
    pg.on('dialog', lambda d: (pg.dlg.append(d.message), d.accept()))
    def route(r):
        u = r.request.url.split('?')[0]
        if 'supabase-js' in u: return r.fulfill(body=MOCK, content_type='application/javascript')
        if u.endswith('auth-guard.js'): return r.fulfill(body=AUTH, content_type='application/javascript')
        if u.startswith('http://t.local/orders/'):
            f = ROOT / u.split('/orders/')[1]
            if f.is_file(): return r.fulfill(body=f.read_bytes(), content_type={'.js': 'application/javascript', '.svg': 'image/svg+xml'}.get(f.suffix, 'text/html; charset=utf-8'))
        return r.fulfill(body='', content_type='text/css' if 'css' in r.request.url else 'application/javascript')
    ctx.route('**/*', route)
    pg.add_init_script(f'window.__DB = {json.dumps(DB)}; window.__FAIL = {json.dumps(fail or {})};' + extra); pg._ctx = ctx
    pg.goto('http://t.local/orders/' + page); pg.wait_for_timeout(500)
    return pg
def clean(pg, extra=()):
    txt = pg.inner_text('body') + ' '.join(pg.dlg) + ' '.join(extra)
    return not any(w.lower() in txt.lower() for w in ENGLISH)
def toast(pg, name, call, key, kind, want):
    pg.evaluate("([k, v]) => { window.__FAIL = { [k]: v }; const t = document.getElementById('toast'); t.textContent = ''; }", [key, E(kind)])
    n = len(pg.con); pg.evaluate(call); pg.wait_for_timeout(250); got = pg.inner_text('#toast')
    check(f'{name} [{kind}]: "{want}"', got == want and clean(pg), got)
    check(f'{name} [{kind}]: tekninen virhe konsoliin', any(E(kind)['error']['message'] in c or 'JSHandle' in c or 'Object' in c for c in pg.con[n:]), pg.con[n:])
def shots(page, tag_fn):
    for tag, vp in VIEWS: run(f'kuva {page} {tag}', lambda: tag_fn(tag, vp))

with sync_playwright() as p:
    b = p.chromium.launch()

    def t_kalenteri():
        pg = new('kalenteri.html')
        for kind, want in (('net', NET), ('rls', OIK), ('jwt', OIK), ('muu', muu('Tehtävän tallennus'))):
            toast(pg, 'kalenteri, tehty-merkintä', f'openTodoModal({json.dumps(TODO)}); toggleTodoDoneFromModal()', 'todos.update', kind, want)
        pg.evaluate("closeTodoModal(); openAddTodo('2026-12-29'); document.getElementById('atTitle').value = 'Uusi'")
        toast(pg, 'kalenteri, uusi tehtävä', 'saveAddTodo()', 'todos.insert', 'muu', muu('Tehtävän tallennus'))
        check('kalenteri: lisäysikkuna jää auki, yksi insert lähetetty', pg.evaluate("document.getElementById('addTodoModal').classList.contains('open')") and pg.evaluate("__LOG.filter(x => x.t=='todos' && x.op=='insert').length") == 1)
        check('kalenteri: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('kalenteri', t_kalenteri)
    def k_kuva(tag, vp):
        pg = new('kalenteri.html', vp); pg.evaluate("openAddTodo('2026-12-29'); document.getElementById('atTitle').value = 'Uusi'")
        toast(pg, f'kalenteri {tag}', 'saveAddTodo()', 'todos.insert', 'net', NET); pg.screenshot(path=str(OUT / f'virhe_kalenteri_{tag}.png')); pg._ctx.close()
    shots('kalenteri', k_kuva)

    def t_todo():
        pg = new('todo.html', fail={'todos.select': E('net')})
        check('todo, tehtävien lataus [net] (listat onnistuvat)', pg.inner_text('#toast') == NET and clean(pg), pg.inner_text('#toast')); pg._ctx.close()
        pg = new('todo.html', fail={'checklists.select': E('muu')})
        check('todo, listojen lataus', pg.inner_text('#toast') == muu('Listojen lataus') and clean(pg), pg.inner_text('#toast')); pg._ctx.close()
        pg = new('todo.html')
        pg.evaluate("openModal(true); document.getElementById('fTitle').value = 'Uusi'")
        toast(pg, 'todo, lisäys', 'saveTodo()', 'todos.insert', 'rls', OIK)
        pg.evaluate(f'openModal(true, {json.dumps(TODO)})')
        toast(pg, 'todo, muokkaus', 'saveTodo()', 'todos.update', 'muu', muu('Tehtävän tallennus'))
        pg.evaluate("document.getElementById('cli-l1').value = 'kohta'")
        toast(pg, 'todo, listan kohta', "addCI('l1')", 'checklist_items.insert', 'net', NET)
        pg.evaluate("openNewListModal(true); document.getElementById('fListName').value = 'X'")
        toast(pg, 'todo, uusi lista', 'saveNewList()', 'checklists.insert', 'muu', muu('Listan luonti'))
        check('todo: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('todo', t_todo)
    def td_kuva(tag, vp):
        pg = new('todo.html', vp); pg.evaluate("openModal(true); document.getElementById('fTitle').value = 'Uusi'")
        toast(pg, f'todo {tag}', 'saveTodo()', 'todos.insert', 'rls', OIK); pg.screenshot(path=str(OUT / f'virhe_todo_{tag}.png')); pg._ctx.close()
    shots('todo', td_kuva)

    def t_lasku():
        pg = new('laskutus.html', fail={'quotes.select': E('net')})
        check('laskutus, projektien lataus [net]', pg.inner_text('#toast') == NET and clean(pg), pg.inner_text('#toast')); pg._ctx.close()
        pg = new('laskutus.html', fail={'invoice_items.select': E('muu')})
        check('laskutus, laskuerien lataus', pg.inner_text('#toast') == muu('Laskuerien lataus') and clean(pg), pg.inner_text('#toast')); pg._ctx.close()
        pg = new('laskutus.html'); pg.evaluate("openDetail('q1'); openSentModal('i1')")
        toast(pg, 'laskutus, lähetetyksi', 'saveSent()', 'invoice_items.update', 'muu', muu('Lähetetyksi merkitseminen'))
        check('laskutus: virheessä ei muistutusta eikä tilanmuutosta', pg.evaluate("__LOG.filter(x => x.t=='todos').length") == 0 and pg.evaluate("invoiceItems.q1[0].status") == 'odottaa')
        pg.evaluate("closeSentModal(); openPaidModal('i3')")
        toast(pg, 'laskutus, maksetuksi', 'savePaid()', 'invoice_items.update', 'rls', OIK)
        pg.evaluate('closePaidModal()')
        toast(pg, 'laskutus, palautus', "resetStatus('i3')", 'invoice_items.update', 'net', NET)
        toast(pg, 'laskutus, koko lasku', 'markAllSent()', 'invoice_items.update', 'muu', muu('Lähetetyksi merkitseminen'))
        check('laskutus: ei sivuvirheitä', not pg.errs, pg.errs); pg._ctx.close()
    run('laskutus', t_lasku)
    def l_kuva(tag, vp):
        pg = new('laskutus.html', vp); pg.evaluate("openDetail('q1'); openPaidModal('i3')")
        toast(pg, f'laskutus {tag}', 'savePaid()', 'invoice_items.update', 'net', NET); pg.screenshot(path=str(OUT / f'virhe_laskutus_{tag}.png')); pg._ctx.close()
    shots('laskutus', l_kuva)

    for page in ('metsalog.html', 'metsalog_kuskit.html'):
        def t_metsa():
            pg = new(page, fail={'forest_spots.select': E('net')})
            got = pg.inner_text('#list').strip(); check(f'{page}, lataus [net]', got == NET and clean(pg), got); pg._ctx.close()
            pg = new(page, extra="""navigator.geolocation.getCurrentPosition = (ok, err) => err({ code: window.__gps, message: 'User denied Geolocation / Timeout expired' });""")
            for code, want in ((1, 'Sijaintilupa on estetty. Salli sijainti selaimen asetuksista tai klikkaa paikka kartalta.'), (3, 'Sijaintia ei saada. Yritä uudelleen avoimemmalla paikalla tai klikkaa paikka kartalta.')):
                pg.dlg.clear(); pg.evaluate(f'openAddModal(); window.__gps = {code}; getGPS()'); pg.wait_for_timeout(200)
                check(f'{page}, GPS code {code}', pg.dlg == [want] and pg.inner_text('#gps-btn') == '📍 Käytä nykyistä sijaintia', pg.dlg)
            def al(name, setup, call, fail, want):
                pg.dlg.clear(); pg.evaluate(setup); pg.evaluate('f => window.__FAIL = f', fail); pg.evaluate(call); pg.wait_for_timeout(250)
                check(f'{page}, {name}', pg.dlg[-1:] == [want] and clean(pg), pg.dlg)
            al('uusi kasa [muu]', 'openAddModal()', 'saveSpot()', {'forest_spots.insert': E('muu')}, muu('Puukasan tallennus'))
            al('muokkaus [rls]', "openEditModal('s1')", 'saveSpot()', {'forest_spots.update': E('rls')}, OIK)
            al('puulajit [net]', "openEditModal('s1'); addItemRow()", 'saveSpot()', {'forest_spot_items.insert': E('net')},
               'Puulajien tallennus epäonnistui, mutta itse puukasa tallentui. Lataa sivu uudelleen ja lisää puulajit kasan Muokkaa-napista.')
            al('poisto [muu]', "openEditModal('s1')", 'deleteSpot()', {'forest_spots.delete': E('muu')}, muu('Puukasan poisto'))
            check(f'{page}: ikkuna jää auki virheessä, ei sivuvirheitä', not pg.evaluate("document.getElementById('modal-backdrop').classList.contains('hidden')") and not pg.errs, pg.errs); pg._ctx.close()
        run(page, t_metsa)
        def m_kuva(tag, vp):
            pg = new(page, vp, fail={'forest_spots.select': E('net')})
            if tag == 'mob': pg.evaluate('toggleSidebar()'); pg.wait_for_timeout(400)
            pg.screenshot(path=str(OUT / f'virhe_{page[:-5]}_{tag}.png')); pg._ctx.close()
        shots(page, m_kuva)

    def t_tarjoukset():
        for tag, vp in VIEWS:
            ctx = b.new_context(viewport=vp); ctx.set_default_timeout(4000); pg = ctx.new_page(); errs = []; dlg = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('dialog', lambda d: (dlg.append(d.message), d.accept('Uusi nimi') if d.type == 'prompt' else d.accept()))
            m = Mock(ROOT, {'quotes': [quote(status='ARCHIVED'), quote(id='t1', is_template=True, template_name='Malli', status='DRAFT')]})
            ctx.route('**/*', m.route)
            ctx.route('**/auth-guard.js', lambda r: r.fulfill(body='window._supabaseClient={auth:{getSession:async()=>({data:{session:null}})}};', content_type='application/javascript'))
            pg.goto('http://t.local/orders/tarjoukset.html'); pg.wait_for_timeout(400)
            acts = (('tila', "setStatus('q1','ORDERED',false)", muu('Tallennus') + '\nMuutosta ei tehty.'), ('nimi', "renameTemplate('t1')", muu('Nimen tallennus')), ('poisto', "deleteQuote('q1')", muu('Poisto')))
            for name, call, want in acts:
                for label, fail, w in (('muu', (409, E('muu')['error']), want), ('rls', (403, E('rls')['error']), OIK + ('\nMuutosta ei tehty.' if name == 'tila' else ''))):
                    m.fail = fail; dlg.clear(); pg.evaluate(call); pg.wait_for_timeout(300)
                    got = dlg[-1] if dlg else ''
                    check(f'tarjoukset {tag}, {name} [{label}]', got == w and not any(x in got for x in ENGLISH), got)
            m.fail = (200, []); dlg.clear(); pg.evaluate("setStatus('q1','ORDERED',false)"); pg.wait_for_timeout(300)
            check(f'tarjoukset {tag}: tyhjä vastaus (RLS) = virhe, tila ei muutu', dlg == [muu('Tallennus') + '\nMuutosta ei tehty.'] and pg.evaluate("allQuotes.find(x=>x.id==='q1').status") == 'ARCHIVED', dlg)
            ctx.route('**/rest/v1/quotes?id=*', lambda r: r.abort())
            dlg.clear(); pg.evaluate("deleteQuote('q1')"); pg.wait_for_timeout(300)
            check(f'tarjoukset {tag}: verkkokatko', dlg[-1:] == [NET] and pg.evaluate("allQuotes.some(x=>x.id==='q1')"), dlg)
            ctx.unroute('**/rest/v1/quotes?id=*'); m.fail = None; dlg.clear(); pg.evaluate("setStatus('q1','ORDERED',false)"); pg.wait_for_timeout(300)
            check(f'tarjoukset {tag}: onnistuva tallennus lähettää tilan eikä ilmoita', dlg == [] and m.log[-1]['b'] == {'is_template': False, 'status': 'ORDERED'} and not errs, (dlg, m.log[-1:], errs))
            ctx.close()
    run('tarjoukset', t_tarjoukset)
    b.close()
done()
