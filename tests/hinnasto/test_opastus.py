# hinnasto.html: opastus oikealla hetkellä (29.12.2026) — piilotus poiston tilalle, kate puuttuu, virheet suomeksi.
# Ajo repon juuresta:  python3 tests/hinnasto/test_opastus.py   (negatiivinen kontrolli: ORDERS_ROOT=<vanha orders-kansio>)
import os, sys, pathlib
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
results = []
def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else '  ← ' + str(info)[:300]))

def route(r):
    url = r.request.url
    if 'supabase-js' in url: return r.fulfill(body=MOCK, content_type='application/javascript')
    if url.endswith('auth-guard.js'): return r.fulfill(body='window._authReady=Promise.resolve();', content_type='application/javascript')
    if 'fonts.googleapis' in url or 'fonts.gstatic' in url: return r.fulfill(body='', content_type='text/css')
    if url.startswith('http://t.local/orders/'):
        f = ROOT / url.split('/orders/')[1].split('?')[0]
        if f.exists(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript'}.get(f.suffix, 'image/svg+xml'))
    return r.abort()

errs, dialogs, pages = [], [], []
def new_page(b, width=1280, height=900):
    pg = b.new_page(viewport={'width': width, 'height': height}); pages.append(pg)
    pg.set_default_timeout(2000)
    pg.route('**/*', route)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
    pg.goto('http://t.local/orders/hinnasto.html'); pg.wait_for_timeout(300)
    return pg

ADD = '''([code, name, extra]) => { const p = Object.assign({ id: crypto_(), code, name, category: 'Pienrauta', unit: 'Kpl', price: 2, vat_percent: 25.5, status: 'active', active: true,
  pricing_model: 'simple', ostohinta: 2, kate_percent: 0, kpl: 1, varasto_maara: null, varasto_alaraja: null, supplier_code: null, barcode: null }, extra);
  __DB.products.push(p); allProducts.push(Object.assign({}, p)); applyFilters(); if (typeof updateNoKateCount === 'function') updateNoKateCount(); return p.id;
  function crypto_() { return 'cccccccc-0000-4000-8000-' + String(__DB.products.length).padStart(12, '0'); } }'''
def add(pg, code, name, **extra): return pg.evaluate(ADD, [code, name, extra])
def log(pg): return pg.evaluate('__LOG')
def writes(pg, n0, table='products'): return [x for x in log(pg)[n0:] if x.get('table') == table and x['op'] != 'select']
def toast(pg): return pg.inner_text('#toast') if pg.is_visible('#toast') else ''
def asktext(pg): return pg.inner_text('.ask-backdrop') if pg.locator('.ask-backdrop').count() else ''
def btn(pg, label): pg.wait_for_timeout(330); pg.locator('.ask-backdrop button', has_text=label).click(); pg.wait_for_timeout(200)
def buttons(pg): return pg.eval_on_selector_all('.ask-backdrop button', 'b => b.map(x => x.textContent)')
def focused(pg): return pg.evaluate('document.activeElement.textContent || document.activeElement.id')
def delete(pg, pid): pg.evaluate("(i) => { deleteProduct(i, 'x'); }", pid); pg.wait_for_timeout(200)
def exists(pg, pid): return pg.evaluate("(i) => __DB.products.find(p => p.id === i) || null", pid)
def shot(pg, name): pg.screenshot(path=str(OUT / (name + '.png')))
def P(pg, k): return pg.evaluate('(k) => __IDS.P[k]', k)

def group(name, fn, b):
    print('--- ' + name)
    try: fn(b)
    except Exception as ex: check(name + ': testit loppuun asti', False, str(ex).split('\n')[0])
    while pages: pages.pop().close()

# ── A1 ───────────────────────────────────────────
def a1_in_use(b):
    pg = new_page(b); rid = P(pg, 'rulla')
    check('✕-nappi kutsuu vain id:llä', pg.eval_on_selector('#tableBody .btn-danger', 'e => /^deleteProduct\\(\'[0-9a-f-]+\'\\)$/.test(e.getAttribute("onclick"))'), pg.eval_on_selector('#tableBody .btn-danger', 'e => e.getAttribute("onclick")'))
    pg.evaluate("(i) => { __DB.product_components.push({ parent_product_id: 'z', component_product_id: i, quantity: 1 }); __DB.quotes.push({ id: 1, sections_json: JSON.stringify([{rows:[{productId:i}]}]) }, { id: 2, sections_json: '[' + i + ']' }, { id: 3, sections_json: '[]' }); }", rid)
    n0 = len(log(pg)); delete(pg, rid); t = asktext(pg)
    check('Käytössä: otsikko ja koodi + nimi', 'Tuotetta ei voi poistaa' in t and '"4000 Rullasalpa" on käytössä:' in t, t)
    check('Käytössä: kaikki kolme syytä', all(x in t for x in ['sillä on varastohistoriaa', 'se on osana kokoonpanoa', 'se on 2 tarjouksessa, ostoksessa tai mallissa']), t)
    check('Käytössä: saldo ja selitys', 'Varastossa on vielä 15 kpl. Saldo jää varastoon ja varaston arvoon.' in t and 'Voit piilottaa sen' in t, t)
    check('Käytössä: napit Peruuta + Piilota tuote, fokus Piilota', buttons(pg) == ['Peruuta', 'Piilota tuote'] and focused(pg) == 'Piilota tuote', [buttons(pg), focused(pg)])
    check('Ikkuna on dialog aria-modal', pg.eval_on_selector('.ask-backdrop .modal', 'e => [e.getAttribute("role"), e.getAttribute("aria-modal")]') == ['dialog', 'true'])
    shot(pg, 'd_poisto_kaytossa')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    check('Esc sulkee, mitään ei kirjoiteta', not asktext(pg) and not writes(pg, n0), writes(pg, n0))
    delete(pg, rid); btn(pg, 'Peruuta')
    check('Peruuta: mitään ei kirjoiteta', not asktext(pg) and not writes(pg, n0), writes(pg, n0))
    delete(pg, rid); btn(pg, 'Piilota tuote'); w = writes(pg, n0)
    check('Piilota: vain update status hidden + active false', [(x['op'], x['payload']) for x in w] == [('update', {'status': 'hidden', 'active': False})], w)
    check('Piilota: toast', toast(pg) == 'Tuote piilotettu. Löydät sen valitsemalla tilaksi Piilotetut.', toast(pg))
    pg.select_option('#filterActive', 'hidden')
    check('Piilotettu löytyy Piilotetut-suodattimella', 'Rullasalpa' in pg.inner_text('#tableBody'))
    delete(pg, rid); t = asktext(pg)
    check('Jo piilotettu: tieto + vain Sulje', 'Tuote on jo piilotettu, joten sitä ei tarvitse poistaa.' in t and buttons(pg) == ['Sulje'], [t, buttons(pg)])
    btn(pg, 'Sulje')

def a1_unused(b):
    pg = new_page(b); pid = add(pg, '4100', "O'Neill <b>naula</b>")
    n0 = len(log(pg)); delete(pg, pid); t = asktext(pg)
    check('Ei käytössä: pysyvän poiston kysymys, nimi tekstinä', 'Poistetaanko tuote pysyvästi?' in t and "4100 O'Neill <b>naula</b>" in t and 'Tuotetta ei voi palauttaa.' in t, t)
    check('Napit ja fokus Peruuta', buttons(pg) == ['Peruuta', 'Piilota tuote', 'Poista pysyvästi'] and focused(pg) == 'Peruuta', [buttons(pg), focused(pg)])
    shot(pg, 'd_poisto_pysyva')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(150)
    check('Enter oletusnapilla ei poista', not writes(pg, n0) and exists(pg, pid))
    pg.evaluate("(i) => { deleteProduct(i); deleteProduct(i); }", pid); pg.wait_for_timeout(200)
    check('Kaksoiskutsu → yksi ikkuna', pg.locator('.ask-backdrop').count() == 1)
    btn(pg, 'Poista pysyvästi'); w = writes(pg, n0)
    check('Poista pysyvästi → yksi delete, rivi poissa', [x['op'] for x in w] == ['delete'] and not exists(pg, pid) and toast(pg) == 'Tuote poistettu', [w, toast(pg)])
    pid = add(pg, '4101', 'Naula B'); n0 = len(log(pg)); delete(pg, pid); btn(pg, 'Piilota tuote')
    check('Käyttämätön: voi myös piilottaa', [x['op'] for x in writes(pg, n0)] == ['update'] and exists(pg, pid)['status'] == 'hidden', writes(pg, n0))

def a1_errors(b):
    pg = new_page(b); pid = add(pg, '4100', 'Naula')
    for table in ['stock_items', 'product_components', 'quotes']:
        pg.evaluate("(t) => { __FAILERR = {}; __FAILERR[t] = { message: 'TypeError: Failed to fetch' }; }", table)
        n0 = len(log(pg)); delete(pg, pid)
        check(f'Tarkistus kaatuu ({table}) → ei poisteta, suomenkielinen ohje', not asktext(pg) and not writes(pg, n0) and 'käyttöä ei saatu tarkistettua' in toast(pg) and exists(pg, pid), [asktext(pg), toast(pg)])
    pg.evaluate("__FAILERR = { 'products:delete': { code: '23503', message: 'violates foreign key constraint' } }")
    delete(pg, pid); btn(pg, 'Poista pysyvästi'); t = asktext(pg)
    check('DELETE 23503 → sama ikkuna tarjoaa piilotuksen', 'Tuotetta ei voi poistaa' in t and 'Piilota tuote' in buttons(pg) and 'foreign' not in t + toast(pg), [t, toast(pg)])
    n0 = len(log(pg)); btn(pg, 'Piilota tuote')
    check('23503-ikkunasta piilotus onnistuu', exists(pg, pid)['status'] == 'hidden', writes(pg, n0))
    pid = add(pg, '4101', 'Naula C'); pg.evaluate("__FAILERR = { 'products:delete': { empty: true } }")
    delete(pg, pid); btn(pg, 'Poista pysyvästi')
    check('Hiljainen RLS-poisto → virhe, ei "poistettu"', 'ei poistettu' in toast(pg) and exists(pg, pid), toast(pg))
    pg.evaluate("__FAILERR = { 'products:update': { empty: true } }"); delete(pg, pid); btn(pg, 'Piilota tuote')
    check('Hiljainen RLS-piilotus → virhe', 'ei saatu piilotettua' in toast(pg), toast(pg))

def a1_modal_open(b):
    pg = new_page(b); pid = add(pg, '4100', 'Naula')
    pg.evaluate("(i) => openEdit(i)", pid); pg.fill('#fName', 'Kesken')
    delete(pg, pid); pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    check('Kysymys ei sotke auki olevaa tuoteikkunaa', pg.is_visible('#modal') and pg.input_value('#fName') == 'Kesken' and not asktext(pg))

# ── A2 ───────────────────────────────────────────
def new_product(pg, osto='2', kate='', supplier='', cat='Pienrauta'):
    pg.click('#newBtn'); pg.select_option('#fCategory', cat); pg.fill('#fName', 'Uusi naula')
    pg.fill('#fOstohinta', osto); pg.fill('#fKate', kate); pg.fill('#fSupplierCode', supplier)
def save(pg): n0 = len(log(pg)); pg.click('#saveBtn'); pg.wait_for_timeout(250); return n0

def a2_hint(b):
    pg = new_page(b); hint = '#kateHint'
    pg.click('#newBtn'); pg.select_option('#fCategory', 'Pienrauta')
    check('Vihje piilossa ilman ostohintaa', pg.query_selector(hint) and not pg.is_visible(hint))
    pg.fill('#fOstohinta', '2'); check('Vihje näkyy kirjoittaessa', pg.is_visible(hint) and pg.inner_text(hint) == 'Kate 0 %: tuote myydään ostohinnalla.')
    pg.fill('#fKate', '30'); check('Vihje pois kun kate annettu', not pg.is_visible(hint))
    pg.fill('#fKate', '0'); check('Kate 0 → vihje', pg.is_visible(hint))
    pg.fill('#fPrice', '5'); check('Käsin annettu korkeampi hinta → ei "ostohinnalla"-vihjettä', not pg.is_visible(hint))
    pg.click('#cancelBtn'); pg.evaluate("openEdit(__IDS.P.rulla)"); pg.wait_for_timeout(200)
    check('Vihje näkyy avattaessa', pg.is_visible(hint))
    pg.select_option('#fPricingModel', 'cubic'); check('Kuutiomallissa ei vihjettä', not pg.is_visible(hint))

def a2_ask(b):
    pg = new_page(b); new_product(pg); n0 = save(pg); t = asktext(pg)
    check('Uusi tuote ilman katetta → kysymys, ei vielä kirjoitusta', 'Kate puuttuu' in t and 'Tuote myydään ostohinnalla 2,00 €.' in t and not writes(pg, n0), [t, writes(pg, n0)])
    check('Fokus Lisää kate', focused(pg) == 'Lisää kate', focused(pg))
    shot(pg, 'd_kate_kysymys')
    btn(pg, 'Lisää kate')
    check('Lisää kate: ei tallenna, ikkuna auki, fokus fKate', not writes(pg, n0) and pg.is_visible('#modal') and not asktext(pg) and pg.evaluate('document.activeElement.id') == 'fKate')
    save(pg); pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    check('Esc: ei tallenna', not writes(pg, n0) and pg.is_visible('#modal') and not asktext(pg))
    pg.dblclick('#saveBtn'); pg.wait_for_timeout(250)
    check('Kaksoisklikkaus Tallenna → yksi kysymys, ei kirjoitusta', pg.locator('.ask-backdrop').count() == 1 and not writes(pg, n0), writes(pg, n0))
    btn(pg, 'Tallenna ilman katetta'); w = writes(pg, n0)
    check('Tallenna ilman katetta → yksi insert, kate 0', [x['op'] for x in w] == ['insert'] and w[0]['payload'][0]['kate_percent'] == 0, w)

def a2_when(b):
    pg = new_page(b)
    def run(label, expect_ask, edit=None, **saved):
        pid = add(pg, str(4200 + len(results)), 'T ' + label, **saved)
        pg.evaluate('closeModal()'); pg.evaluate("(i) => openEdit(i)", pid); pg.wait_for_timeout(150)
        if edit: edit()
        n0 = save(pg); asked = bool(asktext(pg)); w = writes(pg, n0)
        check(label, asked == expect_ask and bool(w) != expect_ask, [asktext(pg), w])
        if asked: pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    run('Tallennettu kate 0, hinta > 0 → ei kysytä', False)
    run('Kate poistettu (oli 30 %) → kysytään', True, lambda: pg.fill('#fKate', ''), kate_percent=0.3, price=2.6)
    run('Tallennettu hinta 0 → kysytään', True, lambda: pg.fill('#fOstohinta', '3'), price=0, ostohinta=None)
    run('Tila Piilotettu → ei kysytä', False, lambda: pg.select_option('#fActive', 'hidden'), price=0)
    run('Kategoria Työ (none) → ei kysytä', False, category='Työ', price=0)
    run('Ostohinta puuttuu → ei kysytä', False, price=0, ostohinta=None, status='stock_only')

def a2_supplier(b):
    pg = new_page(b); new_product(pg, supplier='20'); n0 = save(pg); t = asktext(pg)
    check('Numero 20 + ei katetta → Kuuluiko-kysymys', 'Kuuluiko 20 kenttään Kate %?' in t and 'Toimittajan tuotenumerossa lukee 20, ja kate puuttuu.' in t and not writes(pg, n0), t)
    check('Napit ja fokus siirrossa', buttons(pg) == ['Peruuta', 'Tallenna näin', 'Siirrä kenttään Kate %'] and focused(pg) == 'Siirrä kenttään Kate %', [buttons(pg), focused(pg)])
    shot(pg, 'd_kate_siirto')
    btn(pg, 'Siirrä kenttään Kate %')
    v = [pg.input_value('#fKate'), pg.input_value('#fSupplierCode'), pg.input_value('#fPrice')]
    check('Siirto: kate 20, numero tyhjä, hinta 2,4, ei tallennettu', v == ['20', '', '2.4000'] and not writes(pg, n0), v)
    n0 = save(pg); w = writes(pg, n0)
    check('Siirron jälkeen tallentuu kysymättä', not asktext(pg) and w and w[0]['payload'][0]['kate_percent'] == 0.2 and w[0]['payload'][0]['supplier_code'] is None, w)
    pg.evaluate('closeModal()'); new_product(pg, supplier='12,5'); n0 = save(pg); btn(pg, 'Siirrä kenttään Kate %')
    check('Pilkkuluku 12,5 siirtyy', pg.input_value('#fKate') == '12.5' and pg.input_value('#fPrice') == '2.2500', [pg.input_value('#fKate'), pg.input_value('#fPrice')])
    pg.evaluate('closeModal()'); new_product(pg, supplier='20'); n0 = save(pg); btn(pg, 'Tallenna näin'); w = writes(pg, n0)
    check('Tallenna näin → numero säilyy, ei toista kysymystä', not asktext(pg) and w and w[0]['payload'][0]['supplier_code'] == '20', w)
    pg.evaluate('closeModal()'); pg.evaluate("openEdit(__IDS.P.rulla)"); pg.wait_for_timeout(150)
    pg.fill('#fSupplierCode', '15'); n0 = save(pg)
    check('Vanha 0-kate, numero muutettu → kysytään', 'Kuuluiko 15' in asktext(pg), asktext(pg)); btn(pg, 'Tallenna näin')
    pg.evaluate("openEdit(__IDS.P.rulla)"); pg.wait_for_timeout(150); save(pg)
    check('Numero ennallaan → ei kysytä uudelleen', not asktext(pg))
    pg.evaluate('closeModal()'); new_product(pg, supplier='1234'); save(pg)
    check('Nelinumeroinen numero → tavallinen kate-kysymys', 'Kate puuttuu' in asktext(pg) and 'Kuuluiko' not in asktext(pg), asktext(pg))

# ── A3 ───────────────────────────────────────────
def a3(b):
    pg = new_page(b)
    pg.evaluate("showToast('Virhe <b>x</b>', 'error')"); pg.wait_for_timeout(3900)
    check('Virhe pysyy yli 3,5 s', pg.is_visible('#toast'))
    check('Virhe: role=alert, textContent, ✕-nappi', pg.get_attribute('#toast', 'role') == 'alert' and 'Virhe <b>x</b>' in toast(pg) and pg.get_attribute('#toast button', 'aria-label') == 'Sulje ilmoitus', toast(pg))
    pg.click('#toast button'); check('✕ sulkee', not pg.is_visible('#toast'))
    pg.evaluate("showToast('a', 'error'); showToast('Ok', 'success')")
    check('Uusi ilmoitus korvaa, role=status, ei ✕', toast(pg) == 'Ok' and pg.get_attribute('#toast', 'role') == 'status' and pg.locator('#toast button').count() == 0)
    pg.wait_for_timeout(3800); check('Onnistuminen häviää 3,5 s jälkeen', not pg.is_visible('#toast'))
    def err_case(label, e, want):
        pg.evaluate("(e) => { __FAILERR = { products: e }; loadProducts(); }", e); pg.wait_for_timeout(250)
        check(label, want in toast(pg) and e['message'] not in toast(pg), toast(pg))
    for m in ['TypeError: Failed to fetch', 'NetworkError when attempting to fetch resource.', 'TypeError: Load failed']:
        err_case('Verkkokatko: ' + m, {'message': m}, 'Verkkoyhteys ei toimi.')
    err_case('42501', {'code': '42501', 'message': 'permission denied'}, 'Ei oikeutta.')
    err_case('JWT', {'code': 'PGRST301', 'message': 'JWT expired'}, 'Ei oikeutta.')
    err_case('Muu latausvirhe', {'code': 'XX', 'message': 'kaboom'}, 'Tuotteiden lataus epäonnistui.')
    pg.evaluate("__FAILERR = {}"); pg.evaluate("openEdit(__IDS.P.rulla)"); pg.wait_for_timeout(150)
    pg.evaluate("__FAILERR = { 'products:update': { message: 'TypeError: Failed to fetch' } }"); save(pg)
    check('Tallennus verkkokatkossa: ohje, ikkuna auki', 'Verkkoyhteys ei toimi.' in toast(pg) and pg.is_visible('#modal'), toast(pg))
    pg.evaluate("__FAILERR = { 'products:update': { empty: true } }"); save(pg)
    check('Hiljainen RLS-tallennus → virhe, ikkuna auki', 'Tallennus ei onnistunut' in toast(pg) and pg.is_visible('#modal'), toast(pg))
    pg.evaluate("__FAILERR = {}"); pg.evaluate('closeModal()')
    pg.evaluate("openEdit(__IDS.P.rulla)"); pg.wait_for_timeout(150); pg.select_option('#fPricingModel', 'assembly')
    pg.evaluate("addComponent(__IDS.P.ruuvi)"); pg.evaluate("__FAILERR = { 'product_components:insert': { message: 'kaboom' } }"); save(pg); pg.wait_for_timeout(300)
    check('Komponenttivirhe ei jää onnistumisilmoituksen alle', 'kokoonpanon osia ei saatu tallennettua' in toast(pg) and 'kaboom' not in toast(pg), toast(pg))
    pg.evaluate("__FAILERR = { product_categories: { code: 'XX', message: 'kaboom' } }"); 
    check('Kategoriavirhe suomeksi', pg.evaluate("catErrorMsg({ code: 'XX', message: 'kaboom' })") == 'Tallennus epäonnistui. Yritä uudelleen.')
    pg.evaluate("__FAILERR = { products: { message: 'kaboom' } }; csvRows = [{ code: '1', name: 'a', price: 1 }]; catsFromDb = false; document.getElementById('csvImportBtn').disabled = false; document.getElementById('csvImportBtn').click();"); pg.wait_for_timeout(200)
    check('CSV-virhe suomeksi', toast(pg).startswith('Tuontivirhe: Tallennus epäonnistui') and 'kaboom' not in toast(pg), toast(pg))

# ── A4 ───────────────────────────────────────────
def a4(b):
    pg = new_page(b)
    add(pg, '10000', 'Iso koodi', price=0, ostohinta=None); add(pg, '999', 'Pieni <koodi>', price=0, ostohinta=None)
    add(pg, '4300', 'Katteellinen', kate_percent=0.2); add(pg, '4301', 'Piilotettu', status='hidden'); add(pg, '4302', 'Koottu', pricing_model='assembly')
    add(pg, '4303', 'Luokaton', category=None); add(pg, '2001', 'Kuutio', category='Hirret', pricing_model='cubic', kuutiohinta=350, ostohinta=None, price=5)
    exp = pg.evaluate("allProducts.filter(p => p.status !== 'hidden' && p.pricing_model !== 'assembly' && !p.kate_percent && p.category !== 'Työ').length")
    check('Välilehden luku', pg.inner_text('#tab-nokate').strip() == f'Kate puuttuu {exp}', [pg.inner_text('#tab-nokate'), exp])
    pg.click('#tab-nokate'); v = '#view-nokate'; t = pg.inner_text(v)
    check('Vain tämä näkymä näkyy', pg.is_visible(v) and not pg.is_visible('#view-all') and not pg.is_visible('#view-low'))
    heads = pg.eval_on_selector_all(v + ' h3', 'e => e.map(x => x.textContent)')
    zero = pg.evaluate("allProducts.filter(isNoKate).filter(p => !(p.price > 0)).length")
    check('Kaksi ryhmää lukuineen', heads == [f'Myyntihinta puuttuu ({zero})', f'Myydään ostohinnalla ({exp - zero})'], heads)
    check('Selitteet', 'Nämä voi myydä myymälässä vahingossa nollalla.' in t and 'Osa voi olla tahallisia.' in t, t)
    check('Mukana ilman kategoriaa, ei Työ/piilotettu/kokoonpano/katteellinen', 'Luokaton' in t and not any(x in t for x in ['Asennustyö', 'Katteellinen', 'Piilotettu', 'Koottu']), t)
    codes = pg.eval_on_selector_all(v + ' .nokate-group:first-child table tbody tr', 'r => r.map(x => x.cells[0].textContent)')
    check('Koodit numerojärjestyksessä', codes == sorted(codes, key=int) and '999' in codes and '10000' in codes, codes)
    check('Cubic: kuutiohinta €/m³; puuttuva ostohinta "puuttuu"', '350,00 €/m³' in t and 'puuttuu' in pg.inner_text(v + ' tr:has-text("Iso koodi")'), t)
    check('Nimi tekstinä', 'Pieni <koodi>' in t)
    shot(pg, 'd_nokate')
    pg.locator(v + ' tr', has_text='Luokaton').get_by_role('button', name='Avaa').click(); pg.wait_for_timeout(200)
    check('Avaa → tuoteikkuna', pg.is_visible('#modal') and pg.input_value('#fName') == 'Luokaton')
    pg.fill('#fKate', '25'); save(pg); pg.wait_for_timeout(300)
    check('Tallennuksen jälkeen sama välilehti, lista ja luku päivittyneet', pg.is_visible(v) and 'Luokaton' not in pg.inner_text(v) and pg.inner_text('#tab-nokate').strip() == f'Kate puuttuu {exp - 1}', pg.inner_text('#tab-nokate'))
    pg.click('#tab-low'); check('Vaihto Vähänä-välilehdelle', pg.is_visible('#view-low') and not pg.is_visible(v))
    pg.click('#tab-all'); check('Vaihto Hinnastoon', pg.is_visible('#view-all') and not pg.is_visible(v) and not pg.is_visible('#view-low'))
    pg.evaluate("allProducts.forEach(p => p.kate_percent = 0.1); updateNoKateCount()"); pg.click('#tab-nokate')
    check('Tyhjänä ✓-teksti, ei lukua', pg.inner_text(v) == 'Kaikilla tuotteilla on kate ✓' and pg.inner_text('#tab-nokate').strip() == 'Kate puuttuu', pg.inner_text(v))
    pg.evaluate("__FAILERR = { product_categories: { code: '42P01', message: 'x' } }; loadProducts()"); pg.wait_for_timeout(300)
    check('Ilman kategorialistaa: näkyy ilman rajausta, ei kaadu', 'Asennustyö' in pg.inner_text(v), pg.inner_text(v))

# ── Käsin annettu hinta ei katoa avattaessa (29.12.2026) ──
def keep_price(b):
    pg = new_page(b); pid = add(pg, '4200', 'Käsin hinnoiteltu', price=7, ostohinta=None)
    pg.evaluate("(i) => { const p = allProducts.find(x => x.id === i); p.status = 'stock_only'; openEdit(i); }", pid); pg.wait_for_timeout(250)
    check('Hinta ilman ostohintaa näkyy avattaessa', float(pg.input_value('#fPrice') or 0) == 7, pg.input_value('#fPrice'))
    pg.click('#saveBtn'); pg.wait_for_timeout(300)
    u = [x['payload'] for x in pg.evaluate('__LOG') if x.get('table') == 'products' and x.get('op') == 'update']
    check('Hinta ilman ostohintaa säilyy tallennuksessa', u and u[-1]['price'] == 7, u)

# ── Mobiili ──────────────────────────────────────
def mobile(b):
    pg = new_page(b, width=390, height=800)
    def fits(label):
        r = pg.evaluate("(() => { const m = document.querySelector('.ask-backdrop .modal'); return [document.documentElement.scrollWidth, m ? m.scrollWidth - m.clientWidth : 0, [...document.querySelectorAll('.ask-backdrop button')].every(x => { const r = x.getBoundingClientRect(); return r.left >= 0 && r.right <= 390; })]; })()")
        check('Mobiili ' + label + ': ei vaakavieritystä', r[0] <= 390 and r[1] <= 0 and r[2], r)
    delete(pg, P(pg, 'rulla')); fits('käytössä-ikkuna'); shot(pg, 'm_poisto_kaytossa'); pg.keyboard.press('Escape')
    pid = add(pg, '4100', 'Pitkänimisentuotteen_yhdyssanahirviö_ilman_välejä_100x200x3000'); delete(pg, pid); fits('poisto-ikkuna'); shot(pg, 'm_poisto_pysyva'); pg.keyboard.press('Escape')
    new_product(pg); save(pg); fits('kate-kysymys'); shot(pg, 'm_kate_kysymys'); pg.keyboard.press('Escape')
    pg.fill('#fSupplierCode', '20'); save(pg); fits('siirtokysymys'); shot(pg, 'm_kate_siirto'); pg.keyboard.press('Escape')
    pg.locator('#kateHint').scroll_into_view_if_needed(); shot(pg, 'm_kate_vihje')
    pg.locator('#saveBtn').scroll_into_view_if_needed()
    pg.evaluate("showToast('Verkkoyhteys ei toimi. Tarkista yhteys ja yritä uudelleen.', 'error')"); pg.wait_for_timeout(300)
    a, s = pg.locator('#toast').bounding_box(), pg.locator('#saveBtn').bounding_box()
    check('Mobiili: virheilmoitus ei peitä Tallenna-nappia', a['y'] + a['height'] < s['y'] and a['x'] >= 0 and a['x'] + a['width'] <= 390, [a, s]); shot(pg, 'm_virhe')
    pg.click('#toast button'); pg.evaluate('closeModal()')
    add(pg, '4101', 'Hinnaton naula', price=0, ostohinta=None); pg.click('#tab-nokate')
    check('Mobiili: Kate puuttuu -näkymä kortteina', pg.locator('#view-nokate .product-card').first.is_visible() and not pg.locator('#view-nokate table').first.is_visible() and pg.evaluate('document.documentElement.scrollWidth') <= 390)
    shot(pg, 'm_nokate')
    d = new_page(b); d.evaluate("openEdit(__IDS.P.rulla)"); d.wait_for_timeout(200); shot(d, 'd_kate_vihje')
    d.evaluate("showToast('Tuotteen käyttöä ei saatu tarkistettua, joten sitä ei poistettu. Tarkista verkkoyhteys ja yritä uudelleen.', 'error')"); d.wait_for_timeout(300); shot(d, 'd_virhe')

with sync_playwright() as p:
    b = p.chromium.launch()
    for n, f in [('A1 käytössä', a1_in_use), ('A1 poisto', a1_unused), ('A1 virheet', a1_errors), ('A1 tuoteikkuna auki', a1_modal_open),
                 ('A2 vihje', a2_hint), ('A2 kysymys', a2_ask), ('A2 ehdot', a2_when), ('A2 toimittajan nro', a2_supplier), ('A3', a3), ('A4', a4), ('Hinta säilyy', keep_price), ('Mobiili', mobile)]:
        group(n, f, b)
    check('Ei JS-virheitä', not errs, errs)
    check('Ei selaimen confirm/alert-ikkunoita', not dialogs, dialogs)
    b.close()
ok = sum(1 for _, k in results if k)
print(f"\n{ok}/{len(results)} OK  (kuvakaappaukset: {OUT})")
sys.exit(0 if ok == len(results) else 1)
