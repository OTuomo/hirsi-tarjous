# varasto.html:n selaintestit — kirjausten tapahtumapäivä (migraatio v5, 11.12.2026). Playwright + mock-Supabase.
# Ajo repon juuresta:  python3 tests/varasto/test_varasto.py
# Ei koske oikeaan kantaan. (Vaihe 27:n laajemmat varasto.html-testit eivät jääneet talteen — tämä on alku.)
import sys, pathlib, json, datetime
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1] / 'orders'
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
TD = datetime.date.today().isoformat(); YD = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
fday = lambda iso: '%d.%d.%d' % (int(iso[8:10]), int(iso[5:7]), int(iso[0:4]))
results = []
def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else '  ← ' + str(info)[:400]))

def route(r):
    url = r.request.url
    if 'supabase-js' in url: return r.fulfill(body=MOCK, content_type='application/javascript')
    if url.endswith('auth-guard.js'): return r.fulfill(body='window._authReady=Promise.resolve();', content_type='application/javascript')
    if 'fonts.googleapis' in url or 'fonts.gstatic' in url: return r.fulfill(body='', content_type='text/css')
    if url.startswith('http://t.local/orders/'):
        f = ROOT / url.split('/orders/')[1].split('?')[0]
        if f.exists(): return r.fulfill(body=f.read_bytes(), content_type='text/html' if f.suffix == '.html' else 'image/svg+xml')
    return r.abort()

def log(pg): return pg.evaluate('window.__LOG')
def inserts(pg, n0): return [x for x in log(pg)[n0:] if x.get('table') == 'stock_movements' and x.get('op') == 'insert']
def set_date(pg, sel, v, ev='input'): pg.eval_on_selector(sel, "(e, a) => { e.value = a[0]; e.dispatchEvent(new Event(a[1], { bubbles: true })); }", [v, ev])

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    pg = ctx.new_page(); pg.route('**/*', route)
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.goto('http://t.local/orders/varasto.html'); pg.wait_for_timeout(600)
    I = pg.evaluate('__IDS')

    # 1. Kappaletavara: myynti eiliselle
    pg.evaluate("(id) => openPieceMove(id, 'myynti')", I['I']['rulla']); pg.wait_for_timeout(100)
    check('Kappaletavara: Päivä-kenttä, oletus ja max tänään', pg.eval_on_selector('#pmDay', 'e => [e.value, e.max]') == [TD, TD])
    set_date(pg, '#pmDay', YD)
    check('Kappaletavara: menneen päivän varoitus', 'Kirjataan päivälle ' + fday(YD) in pg.inner_text('.dialog'), pg.inner_text('.dialog')[:300])
    pg.fill('#pmQty', '1'); n0 = len(log(pg)); pg.get_by_role('button', name='Kirjaa', exact=True).last.click(); pg.wait_for_timeout(300)
    ins = inserts(pg, n0)
    check('Kappaletavara: happened_on eilinen', ins and ins[0]['payload'][0].get('happened_on') == YD, ins)
    pg.evaluate('closeModal()')

    # 2. Pituustavara: päivä-kenttä
    pg.evaluate("(id) => openLengthMove(id, 'myynti')", I['I']['pelti']); pg.wait_for_timeout(100)
    check('Pituustavara: Päivä-kenttä', pg.query_selector('#lmDay') is not None and pg.eval_on_selector('#lmDay', 'e => e.value') == TD)
    pg.evaluate('closeModal()')

    # 3. Nippu: historia + nosto tänään
    pg.evaluate("(id) => openLot(id)", I['LOT']); pg.wait_for_timeout(300)
    body = pg.inner_text('body')
    check('Nipun historia: tapahtumapäivä + kirjauspäivä', '20.11.2026' in body and 'kirjattu 11.12.2026' in body, body[-600:])
    check('Nipun nosto: Päivä-kenttä tänään', pg.eval_on_selector('#wdDay', 'e => e.value') == TD)
    pg.fill('#wdQty', '1'); n0 = len(log(pg)); pg.get_by_role('button', name='Kirjaa', exact=True).last.click(); pg.wait_for_timeout(300)
    ins = inserts(pg, n0)
    check('Nipun nosto: happened_on tänään', ins and ins[0]['payload'][0].get('happened_on') == TD, ins)
    pg.evaluate('closeModal()'); pg.evaluate("(id) => openLot(id)", I['LOT']); pg.wait_for_timeout(300)
    pg.click('#btnTopup'); pg.wait_for_timeout(100)
    check('Nipun täydennys: Päivä-kenttä', pg.query_selector('#tuDay') is not None)
    pg.evaluate('closeModal(); closeModal();')

    # 4. Uusi nippu: saapumispäivä ei tulevaisuuteen
    pg.evaluate('openNewLot({})'); pg.wait_for_timeout(100)
    check('Uusi nippu: saapumispäivän max tänään + selite', pg.eval_on_selector('#nlDate', 'e => e.max') == TD and 'kirjataan tälle päivälle' in pg.inner_text('.dialog'))
    pg.evaluate('closeModal()')

    # 5. Inventaario: laskentapäivä
    pg.evaluate("setTab('inv')"); pg.wait_for_timeout(100)
    check('Inventaario: laskentapäivä oletuksena tänään, ei varoitusta', pg.eval_on_selector('#invDay', 'e => e.value') == TD and not pg.is_visible('#invPastDay'))
    set_date(pg, '#invDay', YD, 'change')
    check('Inventaario: menneen päivän varoitus', pg.is_visible('#invPastDay') and fday(YD) in pg.inner_text('#invPastDay'), pg.inner_text('#invPastDay'))
    pg.fill('#invSearch', 'Rullasalpa'); pg.dispatch_event('#invSearch', 'input'); pg.wait_for_timeout(200)
    pg.fill('[aria-label="Laskettu määrä: Rullasalpa"]', '7'); n0 = len(log(pg)); pg.press('[aria-label="Laskettu määrä: Rullasalpa"]', 'Enter'); pg.wait_for_timeout(400)
    c = [x for x in log(pg)[n0:] if x.get('rpc') == 'stock_count']
    check('Inventaario: stock_count päivälle + viite sen kuukaudesta', c and c[0]['args'].get('p_happened_on') == YD and c[0]['args'].get('p_ref') == 'Inventaario %d/%d' % (int(YD[5:7]), int(YD[0:4])), c)
    check('Inventaario: toast kertoo päivän', fday(YD) in pg.inner_text('#toast'), pg.inner_text('#toast'))
    pg.reload(); pg.wait_for_timeout(600); pg.evaluate("setTab('inv')")
    check('Inventaario: päivä muistetaan välilehden ajan', pg.eval_on_selector('#invDay', 'e => e.value') == YD)
    pg.screenshot(path=str(OUT / 'inventaario.png'))

    # 6. Virheviestit
    m = pg.evaluate("dbErrorMsg({ code: '23514', message: 'Inventaario on lukittu 31.12.2026 asti. Valitse myöhempi päivä tai avaa lukitus ensin (Varaston arvo -sivu).' })")
    check('Lukitusvirhe näytetään sellaisenaan', m.startswith('Inventaario on lukittu 31.12.2026 asti'), m)
    m = pg.evaluate("dbErrorMsg({ code: '23514', message: 'Saldo ei riitä päivänä 5.12.2026 (saldoa silloin tai myöhemmin vain 1). Tarkista päivä ja määrä.' })")
    check('Takautuvan saldon virhe näytetään sellaisenaan', m.startswith('Saldo ei riitä päivänä 5.12.2026'), m)
    m = pg.evaluate("dbErrorMsg({ code: '23514', message: 'Saldo ei riitä: tällä nipulla/pituudella ei ole saldoa' })")
    check('Tavallinen saldovirhe ennallaan', m.startswith('Saldo ei riitä: otettava määrä'), m)
    hdr = pg.inner_text('.header-right')
    check('Yläpalkissa Varaston arvo -linkki', pg.get_attribute('.header-right a[href="print_varastoarvo.html"]', 'target') == '_blank' and 'Varaston arvo' in hdr, hdr)
    check('Sivulla ei omaa uloskirjautumisnappia (auth-guard.js lisää sen)', pg.query_selector('#logoutBtn') is None and 'Kirjaudu ulos' not in hdr, hdr)
    for t in ['lots', 'pieces', 'inv', 'items']:
        pg.evaluate("(t) => setTab(t)", t)
        if not pg.is_visible('.header-right a[href="print_varastoarvo.html"]'): check('Varaston arvo näkyy välilehdellä ' + t, False); break
    else: check('Varaston arvo näkyy kaikilla välilehdillä', True)
    # 7. Nimikkeen nimi (migraatio v6, 11.12.2026): linkitetyn nimi tulee hinnastosta
    pg.evaluate("setTab('items')"); pg.wait_for_timeout(100)
    pg.evaluate("(id) => startEditItem(itemById(id))", I['I']['rulla']); pg.wait_for_timeout(100)
    check('Linkitetty: nimikenttä lukittu + vihje hinnastoon', pg.eval_on_selector('#ifName', 'e => e.readOnly') and pg.is_visible('#ifNameHint') and pg.get_attribute('#ifNameHint a', 'href') == 'hinnasto.html', pg.inner_text('#ifNameHint') if pg.query_selector('#ifNameHint') else None)
    pg.evaluate("document.getElementById('ifName').value = 'Rullasalpa uusi'")  # vaikka kenttää yritettäisiin muuttaa
    n0 = len(log(pg)); pg.click('#ifSave'); pg.wait_for_timeout(400)
    up = [x for x in log(pg)[n0:] if x.get('table') == 'stock_items' and x.get('op') == 'update']
    check('Linkitetyn tallennus ei lähetä nimeä', up and 'name' not in up[0]['payload'], up)
    check('Linkitetyn tallennus onnistuu', 'Nimike päivitetty' in pg.inner_text('#toast') and pg.evaluate("(id) => itemById(id).name", I['I']['rulla']) == 'Rullasalpa', pg.inner_text('#toast'))
    pg.evaluate("(id) => startEditItem(itemById(id))", I['I']['n200']); pg.wait_for_timeout(100)
    check('Varaston oma nimike: nimi muokattavissa, ei vihjettä', not pg.eval_on_selector('#ifName', 'e => e.readOnly') and not pg.is_visible('#ifNameHint'))
    pg.fill('#ifName', '100x200 kuusi'); n0 = len(log(pg)); pg.click('#ifSave'); pg.wait_for_timeout(400)
    up = [x for x in log(pg)[n0:] if x.get('table') == 'stock_items' and x.get('op') == 'update']
    check('Oman nimikkeen nimi tallentuu', up and up[0]['payload'].get('name') == '100x200 kuusi', up)
    pg.evaluate("(id) => startEditItem(itemById(id))", I['I']['rulla']); pg.wait_for_timeout(50); pg.click('#ifCancel')
    check('Peruutus vapauttaa nimikentän (uusi nimike)', not pg.eval_on_selector('#ifName', 'e => e.readOnly') and not pg.is_visible('#ifNameHint'))
    m = pg.evaluate("dbErrorMsg({ code: '23514', message: 'Hinnastoon linkitetyn nimikkeen nimi tulee hinnastosta' })")
    check('Kannan nimivirhe selkokielellä', m.startswith('Hinnastosta tuodun nimikkeen nimi tulee hinnastosta'), m)
    check('Ei JS-virheitä', not errs, errs)
    b.close()

ok = sum(1 for _, c in results if c)
print(f'\n{ok}/{len(results)} OK')
sys.exit(0 if ok == len(results) else 1)
