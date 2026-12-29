# varasto.html:n selaintestit — kirjausten tapahtumapäivä (migraatio v5, 11.12.2026). Playwright + mock-Supabase.
# Ajo repon juuresta:  python3 tests/varasto/test_varasto.py
# Ei koske oikeaan kantaan. (Vaihe 27:n laajemmat varasto.html-testit eivät jääneet talteen — tämä on alku.)
import os, sys, pathlib, json, datetime
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')  # ORDERS_ROOT=<vanha orders-kansio> = negatiivinen kontrolli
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
        if f.exists(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript'}.get(f.suffix, 'image/svg+xml'))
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

    # 8. Varastopaikan nimen korjaus paikkavalitsimesta (17.12.2026)
    def new(width=1280, loc=True):
        c = b.new_context(viewport={'width': width, 'height': 900}); q = c.new_page(); q.set_default_timeout(3000); q.route('**/*', route)
        e = []; q.on('pageerror', lambda x: e.append(str(x)))
        q.goto('http://t.local/orders/varasto.html'); q.wait_for_timeout(500)
        q.evaluate("setTab('inv')")
        if loc: q.select_option('#invLoc', I['L1']); q.wait_for_timeout(100)
        return q, e
    ren = lambda q, n0: [x for x in log(q)[n0:] if x.get('table') == 'stock_locations' and x.get('op') == 'update']
    BOX = '#invLocBox '
    def rename_tests():
        q, e = new(loc=False)
        check('Nimi: ei nappia kun paikkaa ei ole valittu', q.query_selector(BOX + '.locren') is not None and not q.is_visible(BOX + '.locren'))
        q.select_option('#invLoc', I['L1']); q.wait_for_timeout(100)
        check('Nimi: nappi näkyy kun paikka valittu', q.is_visible(BOX + '.locren'))
        q.click(BOX + '.locren')
        check('Nimi: kenttä esitäytetty, nappi "Tallenna nimi", selite', q.input_value(BOX + '.newloc input') == 'Hylly 1' and q.is_visible(BOX + 'button:has-text("Tallenna nimi")') and 'Nimi muuttuu kaikkialla' in q.inner_text('#invLocBox') and not q.is_visible(BOX + '.locren'), q.inner_text('#invLocBox'))
        q.screenshot(path=str(OUT / 'nimi_auki.png'))
        n0 = len(log(q)); q.press(BOX + '.newloc input', 'Escape')
        check('Nimi: Esc peruu, ei kirjoitusta', not q.is_visible(BOX + '.newloc input') and not ren(q, n0) and q.input_value('#invLoc') == I['L1'])
        q.click(BOX + '.locren'); n0 = len(log(q)); q.press(BOX + '.newloc input', 'Enter'); q.wait_for_timeout(150)
        check('Nimi: muuttumaton nimi ei lähetä mitään', not ren(q, n0) and not q.is_visible(BOX + '.newloc input'))
        q.click(BOX + '.locren'); q.fill(BOX + '.newloc input', '   '); n0 = len(log(q)); q.press(BOX + '.newloc input', 'Enter'); q.wait_for_timeout(150)
        check('Nimi: tyhjä nimi estetään', not ren(q, n0) and 'Anna paikan nimi' in q.inner_text('#invLocBox'))
        q.fill(BOX + '.newloc input', 'vanha HALLI'); q.press(BOX + '.newloc input', 'Enter'); q.wait_for_timeout(150)
        check('Nimi: toisen paikan nimi estetään', not ren(q, n0) and 'on jo olemassa (poistettu käytöstä)' in q.inner_text('#invLocBox'), q.inner_text('#invLocBox'))
        q.fill(BOX + '.newloc input', '  Hylly   yksi <b>x</b> '); n0 = len(log(q)); bal0 = q.evaluate('JSON.stringify(__DB.stock_balance_lines)')
        q.press(BOX + '.newloc input', 'Enter'); q.wait_for_timeout(250); u = ren(q, n0); NEW = 'Hylly yksi <b>x</b>'
        check('Nimi: lähetetään vain siistitty nimi, kerran', len(u) == 1 and u[0]['payload'] == {'name': NEW}, u)
        check('Nimi: ei muita kirjoituksia, saldot ennallaan', not [x for x in log(q)[n0:] if x.get('rpc') or x.get('op') in ('insert', 'delete')] and q.evaluate('JSON.stringify(__DB.stock_balance_lines)') == bal0)
        check('Nimi: sama paikka yhä valittuna uudella nimellä', q.input_value('#invLoc') == I['L1'] and q.eval_on_selector('#invLoc', 'e => e.selectedOptions[0].textContent') == NEW)
        check('Nimi: otsikko ja ilmoitus päivittyvät', NEW in q.inner_text('#invHereTitle') and 'Paikan nimi korjattu' in q.inner_text('#toast'), q.inner_text('#invHereTitle'))
        q.evaluate("setTab('items')"); check('Nimi: paikkalista päivittyy', NEW in q.inner_text('#locList') and 'Hylly 1' not in q.inner_text('#locList'))
        q.evaluate("setTab('pieces')"); check('Nimi: kappaletavaran paikat päivittyvät', NEW in q.inner_text('#pieceList'))
        q.evaluate("setTab('inv')")
        # kirjainkoon korjaus + tuplaklikkaus
        q.click(BOX + '.locren'); q.fill(BOX + '.newloc input', 'HYLLY YKSI <b>X</b>'); n0 = len(log(q))
        q.evaluate("() => { const x = [...document.querySelectorAll('#invLocBox button')].find(y => y.textContent === 'Tallenna nimi'); x.click(); x.click(); }"); q.wait_for_timeout(200)
        check('Nimi: kirjainkoon korjaus onnistuu, tuplaklikkaus = yksi tallennus', len(ren(q, n0)) == 1 and q.evaluate("__DB.stock_locations[0].name") == 'HYLLY YKSI <b>X</b>', ren(q, n0))
        # kantavirheet: toinen käyttäjä ehti ottaa nimen; RLS
        q.evaluate("__FAILERR = { code: '23505', message: 'violates unique constraint \"stock_locations_name_uq\"' }")
        q.click(BOX + '.locren'); q.fill(BOX + '.newloc input', 'Toinen'); q.press(BOX + '.newloc input', 'Enter'); q.wait_for_timeout(200)
        check('Nimi: kannan tuplavirhe selkokielellä, kenttä jää auki', 'Samanniminen varastopaikka' in q.inner_text('#invLocBox') and q.input_value(BOX + '.newloc input') == 'Toinen')
        q.evaluate("__FAILERR = null"); q.press(BOX + '.newloc input', 'Escape')
        # uusi paikka toimii yhä, myös kesken nimen korjauksen
        q.click(BOX + '.locren'); q.select_option('#invLoc', '__new')
        check('Uusi paikka: kenttä tyhjä ja "Lisää paikka" myös kesken korjauksen', q.input_value(BOX + '.newloc input') == '' and q.is_visible(BOX + 'button:has-text("Lisää paikka")') and 'Nimi muuttuu' not in q.inner_text('#invLocBox'))
        q.fill(BOX + '.newloc input', 'Hylly 5'); n0 = len(log(q)); q.press(BOX + '.newloc input', 'Enter'); q.wait_for_timeout(200)
        check('Uusi paikka: luo uuden eikä nimeä vanhaa', not ren(q, n0) and [x['payload'] for x in log(q)[n0:] if x.get('op') == 'insert'] == [[{'name': 'Hylly 5'}]] and q.eval_on_selector('#invLoc', 'e => e.selectedOptions[0].textContent') == 'Hylly 5')
        # uusi nippu: korjaus kesken täytön ei hukkaa tietoja
        q.evaluate("(a) => openNewLot(a)", {'itemId': I['I']['n200'], 'locId': I['L1']}); q.wait_for_timeout(100); q.fill('#nlNote', 'huomio'); q.click('.dialog .locren')
        q.fill('.dialog .newloc input', 'Hylly 1'); q.press('.dialog .newloc input', 'Enter'); q.wait_for_timeout(200)
        check('Uusi nippu: nimi korjattu, muut kentät säilyvät', q.input_value('#nlNote') == 'huomio' and q.input_value('#nlLoc') == I['L1'] and q.eval_on_selector('#nlLoc', 'e => e.selectedOptions[0].textContent') == 'Hylly 1')
        q.click('.dialog .locren'); q.press('.dialog .newloc input', 'Escape')
        check('Uusi nippu: Esc sulkee vain nimikentän', q.is_visible('#nlNote') and not q.is_visible('.dialog .newloc input'))
        q.evaluate('closeModal()')
        q.evaluate("(a) => openLotMove(a, { package_no: 'A1' })", I['LOT']); q.select_option('#mvLoc', I['L1'])
        check('Nipun siirto: ei nimen korjausta', q.query_selector('#mvLoc') is not None and not q.is_visible('.dialog .locren'))
        q.evaluate('closeModal()')
        # Nimikkeet-välilehden nappi
        q.evaluate("setTab('items')"); q.once('dialog', lambda d: d.accept('Hylly A')); n0 = len(log(q)); q.locator('#locList .tr', has_text='Hylly 1').get_by_role('button', name='Korjaa nimi').click(); q.wait_for_timeout(200)
        check('Paikkalista: nimen korjaus', [x['payload'] for x in ren(q, n0)] == [{'name': 'Hylly A'}] and 'Hylly A' in q.inner_text('#locList'))
        check('Nimi: ei JS-virheitä', not e, e)
        m, e = new(390); m.click(BOX + '.locren'); m.screenshot(path=str(OUT / 'm_nimi_auki.png')); m.press(BOX + '.newloc input', 'Escape'); m.screenshot(path=str(OUT / 'm_nimi.png'))
        r = m.locator(BOX + '.locren').bounding_box()
        check('Mobiili: nappi mahtuu ruudulle, ei vaakavieritystä', r and r['x'] + r['width'] <= 390 and m.evaluate('document.documentElement.scrollWidth') <= 390 and not e, r)
    try: rename_tests()
    except Exception as ex: check('Nimen korjaus -testit loppuun asti', False, ex)

    # Uusi nimike: kate % ja myyntihinnan esikatselu (migraatio v7, 23.12.2026)
    def kate_tests():
        def new(width=1280):
            c = b.new_context(viewport={'width': width, 'height': 900}); q = c.new_page(); q.set_default_timeout(3000); q.route('**/*', route)
            e = []; q.on('pageerror', lambda x: e.append(str(x))); q.on('dialog', lambda d: d.accept())
            q.goto('http://t.local/orders/varasto.html'); q.wait_for_timeout(500); q.evaluate("setTab('inv')"); q.wait_for_timeout(300)
            return q, e
        def calls(q): return [x['args'] for x in log(q) if x.get('rpc') == 'stock_create_item']
        def info(q): return q.inner_text('#nnPrice').replace('\xa0', ' ')
        def form(q, name, cat='Pienrauta', cost='', kate=''):
            q.evaluate("openInvNewItem('')"); q.fill('#nnName', name); q.select_option('#nnCat', cat); q.fill('#nnCost', cost); q.fill('#nnKate', kate)
        def save(q): q.get_by_role('button', name='Luo nimike', exact=True).click(); q.wait_for_timeout(400)
        q, e = new()
        form(q, 'Ruuvi A', cost='10', kate='15')
        check('Kate: esikatselu alv 0 ja sis. alv hinnaston alv-kannalla', 'Myyntihinta 11,50 € alv 0' in info(q) and '14,43 € sis. alv' in info(q), info(q))
        q.fill('#nnKate', ''); check('Kate: tyhjä kate varoittaa nollahinnasta', 'jää nollaan' in info(q), info(q))
        q.fill('#nnCost', ''); q.fill('#nnKate', '20'); check('Kate: kate ilman ostohintaa → vihje', 'Anna myös ostohinta' in info(q), info(q))
        q.fill('#nnKate', ''); check('Kate: molemmat tyhjät → ei tekstiä', info(q) == '', info(q))
        q.fill('#nnCost', '10'); q.fill('#nnKate', '12,5'); save(q); a = calls(q)
        check('Kate: 12,5 % lähtee murtolukuna 0.125', len(a) == 1 and a[0].get('p_kate_percent') == 0.125 and a[0]['p_unit_cost'] == 10, a)
        q.evaluate('closeModal()')
        form(q, 'Ruuvi B', cost='10'); save(q); q.get_by_role('button', name='Luo ilman katetta').click(); q.wait_for_timeout(400); a = calls(q)  # 29.12.: puuttuva kate kysytään
        check('Kate: tyhjää katetta ei lähetetä, nimike syntyy silti', len(a) == 2 and 'p_kate_percent' not in a[1], a)
        q.evaluate('closeModal()')
        form(q, 'Ruuvi C', cost='10', kate='0'); check('Kate: 0 % → myyntihinta = ostohinta', 'Myyntihinta 10,00 €' in info(q), info(q))
        save(q); a = calls(q); check('Kate: 0 lähetetään nollana (ei tyhjänä)', len(a) == 3 and a[2].get('p_kate_percent') == 0, a)
        q.evaluate('closeModal()')
        for bad in ['-5', 'abc', '1000', '12,55']:
            form(q, 'Ruuvi D', cost='10', kate=bad); save(q)
            check('Kate: virheellinen "' + bad + '" estetään', len(calls(q)) == 3 and 'Tarkista kate' in q.inner_text('.dialog'), calls(q)); q.evaluate('closeModal()')
        form(q, 'Pelti 2', cat='Kattotarvikkeet', cost='4', kate='50')
        check('Kate: pituustavaralla €/jm', 'Myyntihinta 6,00 €/jm alv 0' in info(q), info(q)); q.evaluate('closeModal()')
        form(q, '150x150', cost='300', kate='20'); q.select_option('#nnCat', 'Hirret')
        check('Kate: nipulla ei kenttää eikä esikatselua', not q.is_visible('#nnKate') and not q.is_visible('#nnPrice'))
        q.fill('#nnW', '150'); q.fill('#nnT', '150'); save(q); a = calls(q)
        check('Kate: nipulle ei lähetetä katetta', len(a) == 4 and 'p_kate_percent' not in a[3], a); q.evaluate('closeModal()')
        q.evaluate('window.__NO_V7 = true'); form(q, 'Ruuvi E', cost='10', kate='20'); save(q)
        check('Kate: ennen migraatiota selkeä viesti', 'Katetta ei voi vielä tallentaa' in q.inner_text('.dialog'), q.inner_text('.dialog')[-300:])
        q.fill('#nnKate', ''); save(q); q.get_by_role('button', name='Luo ilman katetta').click(); q.wait_for_timeout(400); check('Kate: ennen migraatiota ilman katetta toimii', q.evaluate("__DB.stock_items.some(i => i.name === 'Ruuvi E')")); q.evaluate('closeModal()')
        check('Kate: ei JS-virheitä', not e, e)
        form(q, 'Kuvakaappaus', cost='10', kate='15'); q.screenshot(path=str(OUT / 'kate.png'))
        m, e = new(390); form(m, 'Kuvakaappaus', cost='10', kate='15'); m.locator('#nnPrice').scroll_into_view_if_needed(); m.screenshot(path=str(OUT / 'm_kate.png'))
        r = m.locator('#nnKate').bounding_box()
        check('Mobiili: kate mahtuu ruudulle', r and r['x'] >= 0 and r['x'] + r['width'] <= 390 and m.evaluate('document.documentElement.scrollWidth') <= 390 and not e, r)
    try: kate_tests()
    except Exception as ex: check('Kate-testit loppuun asti', False, ex)
    b.close()

ok = sum(1 for _, c in results if c)
print(f'\n{ok}/{len(results)} OK')
sys.exit(0 if ok == len(results) else 1)
