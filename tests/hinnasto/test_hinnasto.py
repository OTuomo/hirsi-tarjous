# hinnasto.html:n selaintestit (Vaihe 27, 10.12.2026): Playwright + mock-Supabase (mock-supabase.js).
# Ajo repon juuresta:  python3 tests/hinnasto/test_hinnasto.py
# Ei koske oikeaan kantaan: Supabase-kirjasto ja auth-guard.js korvataan testissä.
import os, sys, pathlib, json, re
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')  # ORDERS_ROOT=<vanha orders-kansio> = negatiivinen kontrolli
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
results = []
def check(name, cond, info=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else '  ← ' + str(info)))

def route(r):
    url = r.request.url
    if 'supabase-js' in url: return r.fulfill(body=MOCK, content_type='application/javascript')
    if url.endswith('auth-guard.js'): return r.fulfill(body='window._authReady=Promise.resolve();', content_type='application/javascript')
    if 'fonts.googleapis' in url or 'fonts.gstatic' in url: return r.fulfill(body='', content_type='text/css')
    if url.startswith('http://t.local/orders/'):
        f = ROOT / url.split('/orders/')[1].split('?')[0]
        if f.exists(): return r.fulfill(body=f.read_bytes(), content_type={'.html': 'text/html', '.js': 'application/javascript'}.get(f.suffix, 'image/svg+xml'))
    return r.abort()

def new_page(b, width=1280, fail=None):
    pg = b.new_page(viewport={'width': width, 'height': 900})
    pg.route('**/*', route)
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept())
    if fail: pg.add_init_script('window.__PREFAIL=%s' % json.dumps(fail))
    pg.goto('http://t.local/orders/hinnasto.html')
    if fail: pg.evaluate('Object.assign(window.__FAIL, window.__PREFAIL)')
    pg.wait_for_timeout(300)
    return pg, errs

def row_stock(pg, code):
    return pg.evaluate('''(code) => { const tr=[...document.querySelectorAll('#tableBody tr')].find(t=>t.cells[0] && t.cells[0].textContent.trim()===code); return tr ? {t: tr.cells[6].textContent.trim(), red: tr.cells[6].style.color.includes('danger'), title: tr.cells[6].title} : null; }''', code)
def open_edit(pg, key):
    pg.evaluate("(k)=>openEdit(window.__IDS.P[k])", key); pg.wait_for_timeout(250)
def sec(pg): return pg.inner_text('#stockSection') if pg.is_visible('#stockSection') else None
def log(pg): return pg.evaluate('window.__LOG')
def toast(pg): return pg.inner_text('#toast')
def ask(pg, label):  # kate puuttuu -kysymys (29.12.2026)
    b = pg.locator('.ask-backdrop button', has_text=label)
    if b.count(): pg.wait_for_timeout(350); b.click()

with sync_playwright() as p:
    b = p.chromium.launch()
    pg, errs = new_page(b)
    # 0. Aakkosjärjestys oletuksena, myös kategoriaa valittaessa (Tuomo 23.12.2026)
    names = lambda: pg.eval_on_selector_all('#tableBody tr', 'r => r.map(t => t.cells[1].firstChild.textContent.trim())')
    codes = lambda: pg.eval_on_selector_all('#tableBody tr', 'r => r.map(t => t.cells[0].textContent.trim())')
    fi = lambda sel='': pg.evaluate("(c) => allProducts.filter(p => !c || p.category === c).filter(p => filterActive.value === '' || (p.status || 'active') === filterActive.value).map(p => p.name).sort((a, b) => a.localeCompare(b, 'fi', { numeric: true }))", sel)
    check('Lista avautuu aakkosjärjestyksessä', names() and names() == fi(), [names(), fi()])
    check('Nimike-otsikossa nuoli ▲', pg.eval_on_selector('th[data-sort=name]', 'e => e.className') == 'sort-asc')
    pg.select_option('#filterCat', 'Pienrauta'); check('Kategoria valittuna: aakkosjärjestys', len(names()) > 1 and names() == fi('Pienrauta'), names())
    pg.select_option('#filterCat', ''); pg.click('th[data-sort=code]'); check('Koodi-otsikosta koodijärjestykseen numeroina', codes() == sorted(codes(), key=lambda c: int(c or 0)) and pg.eval_on_selector('th[data-sort=name]', 'e => e.className') == '', codes())
    pg.select_option('#filterCat', 'Pienrauta'); check('Valittu järjestys säilyy kategoriaa vaihdettaessa', codes() == sorted(codes(), key=lambda c: int(c or 0)), codes()); pg.select_option('#filterCat', '')
    # 1. Varasto-sarake
    r = row_stock(pg, '4000'); check('Rullasalpa saldo 15 kpl', r and r['t'] == '15 kpl' and not r['red'], r)
    check('Rullasalpa paikat tooltipissä', r and 'Ei paikkaa: 3' in r['title'] and 'Hylly 1: 12' in r['title'], r)
    r = row_stock(pg, '4002'); check('Vastarauta 0 kpl punainen (alaraja 5)', r and r['t'] == '0 kpl' and r['red'], r)
    r = row_stock(pg, '4003'); check('Ruuvi ilman nimikettä + alaraja → 0 Kpl punainen', r and r['t'] == '0 Kpl' and r['red'], r)
    r = row_stock(pg, '2000'); check('Hirsi (nippu) → —', r and r['t'] == '—', r)
    r = row_stock(pg, '10'); check('Työ → —', r and r['t'] == '—', r)
    r = row_stock(pg, '7000'); check('Räystäspelti 7,5 jm punainen (alaraja 8 jm)', r and r['t'] == '7,5 jm' and r['red'], r)
    check('Vähänä-laskuri 3', pg.inner_text('#cnt-low').strip() == '3', pg.inner_text('#cnt-low'))
    # 2. Vähänä-näkymä
    pg.click('#tab-low'); txt = pg.inner_text('#lowStockContent')
    check('Vähänä listaa Vastaraudan, Ruuvin ja Räystäspellin', all(x in txt for x in ['Vastarauta', 'Ruuvi', 'Räystäspelti']) and 'Hirsi' not in txt and 'Rullasalpa' not in txt, txt)
    check('Vähänä näyttää alarajan yksikön jm', '8 jm' in txt, txt)
    pg.click('#tab-all')
    # ≤ -vertailu
    pg.evaluate("allProducts.find(p=>p.code==='4000').varasto_alaraja=15; renderTable(); updateLowCount();")
    check('Saldo = alaraja → hälytys (≤)', row_stock(pg, '4000')['red'] and pg.inner_text('#cnt-low').strip() == '4')
    pg.evaluate("allProducts.find(p=>p.code==='4000').varasto_alaraja=null; renderTable(); updateLowCount();")
    # 3. Haku
    pg.fill('#searchInput', 'abc-1'); check('Haku toimittajan nrolla', pg.evaluate('filtered.map(p=>p.code)') == ['4000'])
    pg.fill('#searchInput', '6412345678901'); check('Haku EAN:llä', pg.evaluate('filtered.map(p=>p.code)') == ['4000'])
    pg.fill('#searchInput', '')
    # 4. Rullasalpa: osio
    open_edit(pg, 'rulla'); s = sec(pg)
    check('Osio: yhteensä 15 kpl', s and 'Yhteensä 15 kpl' in s, s)
    check('Osio: Ei paikkaa ensin, sitten Hylly 1', s and s.index('Ei paikkaa') < s.index('Hylly 1'), s)
    check('Varastomäärä-kenttä poistettu', pg.query_selector('#fVarastoMaara') is None)
    check('Toimittajan nro ja EAN täytetty', pg.input_value('#fSupplierCode') == 'ABC-123' and pg.input_value('#fBarcode') == '6412345678901')
    check('Alaraja näkyy kappaletavaralle (kpl)', pg.is_visible('#stockLimitField') and '(kpl)' in pg.inner_text('#stockLimitField'))
    # Muuta Hylly 1 → laskettu 10
    pg.locator('#stockSection .stock-row', has_text='Hylly 1').get_by_role('button', name='Muuta').click()
    pg.fill('#stQty', '10'); check('Esikatselu 12 → 10 (−2)', '12 → 10 kpl (−2)' in pg.inner_text('#stPanel'), pg.inner_text('#stPanel'))
    n0 = len(log(pg)); pg.click('#stSave'); pg.wait_for_timeout(300)
    calls = [x for x in log(pg)[n0:] if x.get('rpc') == 'stock_count']
    check('stock_count oikeilla arvoilla', len(calls) == 1 and calls[0]['args']['p_counted_qty'] == 10 and calls[0]['args']['p_location_id'] == pg.evaluate('__IDS.L1') and calls[0]['args']['p_ref'].startswith('Inventaario '), calls)
    check('Saldo päivittyi taulukkoon 13 kpl', row_stock(pg, '4000')['t'] == '13 kpl')
    check('Osio päivittyi 13 kpl', 'Yhteensä 13 kpl' in sec(pg))
    check('Toast laskennasta', 'Hylly 1: 12 → 10 (−2)' in toast(pg), toast(pg))
    # Myynti liikaa Ei paikkaa (3)
    pg.locator('#stockSection .stock-row', has_text='Ei paikkaa').get_by_role('button', name='Muuta').click()
    pg.select_option('#stReason', 'myynti'); pg.fill('#stQty', '4'); n0 = len(log(pg)); pg.click('#stSave'); pg.wait_for_timeout(100)
    check('Myynti yli saldon estetään selaimessa', 'Saldo ei riitä' in pg.inner_text('#stPanel') and len(log(pg)) == n0, pg.inner_text('#stPanel'))
    pg.fill('#stQty', '2'); pg.fill('#stRef', '2026-350'); n0 = len(log(pg)); pg.click('#stSave'); pg.wait_for_timeout(300)
    ins = [x for x in log(pg)[n0:] if x.get('table') == 'stock_movements' and x['op'] == 'insert']
    check('Myynti −2 ei paikkaa, viite', len(ins) == 1 and ins[0]['payload'][0]['qty'] == -2 and ins[0]['payload'][0]['reason'] == 'myynti' and ins[0]['payload'][0]['location_id'] is None and ins[0]['payload'][0]['ref'] == '2026-350', ins)
    check('Saldo 11 kpl', 'Yhteensä 11 kpl' in sec(pg), sec(pg))
    # Hävikki
    pg.locator('#stockSection .stock-row', has_text='Hylly 1').get_by_role('button', name='Muuta').click()
    pg.select_option('#stReason', 'havikki'); pg.fill('#stQty', '1'); pg.press('#stQty', 'Enter'); pg.wait_for_timeout(300)
    check('Hävikki Enterillä → 10 kpl', 'Yhteensä 10 kpl' in sec(pg), sec(pg))
    # Laskettu sama määrä → ei kirjausta
    pg.locator('#stockSection .stock-row', has_text='Hylly 1').get_by_role('button', name='Muuta').click()
    pg.fill('#stQty', '9'); n0 = len(log(pg)); pg.click('#stSave'); pg.wait_for_timeout(100)
    check('Laskettu = saldo → ei kirjausta', 'sama kuin nykyinen' in pg.inner_text('#stPanel') and len(log(pg)) == n0)
    pg.get_by_role('button', name='Peruuta').first.click()
    # 5. Lisää paikkaan Hylly 10 saapuminen 5 (tuplaklikkaus)
    pg.click('#stAddLoc'); pg.select_option('#stLocSel', pg.evaluate('__IDS.L2'))
    opts = pg.evaluate("[...document.querySelectorAll('#stLocSel option')].map(o=>o.textContent)")
    check('Paikkalista: ei poistettua, numerojärjestys, uusi paikka', opts == ['— ei paikkaa —', 'Hylly 1', 'Hylly 10', '+ Uusi paikka…'], opts)
    pg.fill('#stQty', '5'); n0 = len(log(pg))
    pg.evaluate("document.getElementById('stSave').click(); document.getElementById('stSave').click();"); pg.wait_for_timeout(300)
    ins = [x for x in log(pg)[n0:] if x.get('table') == 'stock_movements' and x['op'] == 'insert']
    check('Tuplaklikkaus → yksi saapuminen +5 Hylly 10', len(ins) == 1 and ins[0]['payload'][0]['qty'] == 5 and ins[0]['payload'][0]['reason'] == 'saapuminen' and ins[0]['payload'][0]['location_id'] == pg.evaluate('__IDS.L2'), ins)
    check('Paikka muistetaan (varasto_last_loc)', pg.evaluate("localStorage.getItem('varasto_last_loc')") == pg.evaluate('__IDS.L2'))
    check('Yhteensä 15 kpl (1 + 9 + 5)', 'Yhteensä 15 kpl' in sec(pg), sec(pg))
    # 6. Uusi paikka pickerillä
    pg.click('#stAddLoc')
    check('Muistettu paikka esivalittuna', pg.input_value('#stLocSel') == pg.evaluate('__IDS.L2'))
    pg.select_option('#stLocSel', '__new'); pg.fill('.newloc input', 'Kylmähalli – hylly 3'); pg.press('.newloc input', 'Enter'); pg.wait_for_timeout(200)
    newid = pg.evaluate("stockLocs.find(l=>l.name==='Kylmähalli – hylly 3')?.id")
    check('Uusi paikka luotu ja valittu', newid and pg.input_value('#stLocSel') == newid)
    pg.select_option('#stLocSel', '__new'); pg.fill('.newloc input', 'hylly 1'); pg.press('.newloc input', 'Enter'); pg.wait_for_timeout(200)
    check('Olemassa oleva nimi (eri kirjainkoko) → valitsee sen', pg.input_value('#stLocSel') == pg.evaluate('__IDS.L1'))
    pg.select_option('#stLocSel', '__new'); pg.fill('.newloc input', 'vanha halli'); pg.press('.newloc input', 'Enter'); pg.wait_for_timeout(200)
    check('Poistettu paikka → virhe', 'poistettu käytöstä' in pg.inner_text('#stPanel'))
    pg.click('#cancelBtn')
    # 7. Ruuvi: ei varastossa → Lisää varastoon
    open_edit(pg, 'ruuvi'); s = sec(pg)
    check('Ruuvi: Ei varastossa + nappi', 'Ei varastossa' in s and pg.is_visible('#stAddToStock'), s)
    pg.click('#stAddToStock'); pg.select_option('#stLocSel', pg.evaluate('__IDS.L1')); pg.select_option('#stReason', 'count'); pg.fill('#stQty', '7')
    n0 = len(log(pg)); pg.click('#stSave'); pg.wait_for_timeout(400)
    seq = [x.get('rpc') for x in log(pg)[n0:] if x.get('rpc')]
    check('stock_item_for_product → stock_count', seq == ['stock_item_for_product', 'stock_count'], seq)
    check('Ruuvi nyt varastossa 7', 'Yhteensä 7 Kpl' in sec(pg) and row_stock(pg, '4003')['t'] == '7 Kpl' and not row_stock(pg, '4003')['red'], sec(pg))
    pg.click('#cancelBtn')
    # 8. Hirsi, Työ, Räystäspelti
    open_edit(pg, 'hirsi'); s = sec(pg)
    check('Hirsi: nipputeksti + linkki, alaraja piilossa', 'Nipputavara' in s and pg.get_attribute('#stockSection a', 'href') == 'varasto.html?tab=lots' and not pg.is_visible('#stockLimitField'), s)
    pg.click('#cancelBtn'); open_edit(pg, 'tyo')
    check('Työ: osio ja alaraja piilossa', sec(pg) is None and not pg.is_visible('#stockLimitField'))
    pg.click('#cancelBtn'); open_edit(pg, 'pelti'); s = sec(pg)
    check('Räystäspelti: yhteenveto, linkki, ei Muuta-nappia', '3 kpl · 7,5 jm' in s and pg.get_attribute('#stockSection a', 'href') == 'varasto.html?tab=pieces' and pg.locator('#stockSection button').count() == 0, s)
    check('Pituustavaran alaraja jm', '(jm)' in pg.inner_text('#stockLimitField'))
    pg.click('#cancelBtn')
    # Kategorian vaihto lomakkeessa → osio piiloon
    open_edit(pg, 'vasta'); pg.select_option('#fCategory', 'Työ'); pg.wait_for_timeout(50)
    check('Varastossa oleva tuote: osio näkyy kategoriasta riippumatta', sec(pg) is not None)
    pg.click('#cancelBtn')
    pg.click('#newBtn'); pg.select_option('#fCategory', 'Työ'); pg.wait_for_timeout(50)
    check('Uusi tuote, kategoria Työ → osio ja alaraja piiloon', sec(pg) is None and not pg.is_visible('#stockLimitField'))
    pg.select_option('#fCategory', 'Hirret'); pg.wait_for_timeout(50)
    check('Uusi tuote, kategoria Hirret → nipputeksti', 'Nipputavara' in (sec(pg) or ''))
    pg.click('#cancelBtn')
    # 9. Uusi tuote
    pg.click('#newBtn'); pg.select_option('#fCategory', 'Pienrauta'); pg.wait_for_timeout(50)
    check('Uusi tuote: "Tallenna ensin"', 'Tallenna tuote ensin' in (sec(pg) or ''))
    pg.fill('#fName', 'Testisarana'); pg.fill('#fOstohinta', '2'); pg.fill('#fBarcode', '12ab'); pg.click('#saveBtn'); pg.wait_for_timeout(100)
    check('EAN kirjaimilla → virhe', 'EAN-koodissa' in toast(pg), toast(pg))
    pg.fill('#fBarcode', '6412345678901'); pg.click('#saveBtn'); ask(pg, 'Tallenna ilman katetta'); pg.wait_for_timeout(200)
    check('EAN tupla → nimeää toisen tuotteen', 'Rullasalpa' in toast(pg), toast(pg))
    pg.fill('#fBarcode', ' 6412345678902 '); pg.fill('#fSupplierCode', '  SAR  99 '); n0 = len(log(pg)); pg.click('#saveBtn'); ask(pg, 'Tallenna ilman katetta'); pg.wait_for_timeout(300)
    ins = [x for x in log(pg)[n0:] if x.get('table') == 'products' and x['op'] == 'insert']
    pl = ins[0]['payload'][0] if ins else {}
    check('Tallennus: barcode, supplier_code siistitty, ei varasto_maara', pl.get('barcode') == '6412345678902' and pl.get('supplier_code') == 'SAR 99' and 'varasto_maara' not in pl, pl)
    check('Uusi kappaletavara → ikkuna jää auki muokkaustilaan', pg.is_visible('#modal') and pg.inner_text('#modalTitle') == 'Muokkaa tuotetta' and pg.is_visible('#stAddToStock'), sec(pg))
    check('Toast kertoo varastosta', 'voit nyt lisätä sen varastoon' in toast(pg), toast(pg))
    pg.click('#stAddToStock'); pg.select_option('#stLocSel', pg.evaluate('__IDS.L1')); pg.fill('#stQty', '4'); pg.click('#stSave'); pg.wait_for_timeout(400)
    check('Uusi tuote heti varastoon: 4 Kpl', 'yhteensä 4 kpl' in (sec(pg) or '').lower(), sec(pg))
    pg.click('#cancelBtn')
    pg.click('#newBtn'); pg.select_option('#fCategory', 'Työ'); pg.fill('#fName', 'Testityö'); pg.fill('#fOstohinta', '40'); pg.click('#saveBtn'); pg.wait_for_timeout(300)
    check('Uusi Työ-tuote → ikkuna sulkeutuu kuten ennen', not pg.is_visible('#modal') and toast(pg) == 'Tuote lisätty ✓', toast(pg))
    # olemassa olevan päivitys ei koske varasto_maaraan
    open_edit(pg, 'vasta'); pg.fill('#fVarastoAlaraja', '3'); n0 = len(log(pg)); pg.click('#saveBtn'); pg.wait_for_timeout(300)
    up = [x for x in log(pg)[n0:] if x.get('table') == 'products' and x['op'] == 'update']
    check('Päivitys: alaraja 3, ei varasto_maaraa', up and up[0]['payload']['varasto_alaraja'] == 3 and 'varasto_maara' not in up[0]['payload'], up)
    check('Ei JS-virheitä', not errs, errs)

    # 10. Latausvirhe
    pg2, errs2 = new_page(b, fail={'stock_product_balances': True})
    pg2.evaluate('loadProducts()'); pg2.wait_for_timeout(300)
    check('Latausvirhe: toast', 'Varaston saldoja ei saatu' in toast(pg2), toast(pg2))
    open_edit(pg2, 'rulla'); check('Latausvirhe: osiossa viesti', 'ei saatu ladattua' in (sec(pg2) or ''))
    check('Latausvirhe: Varasto-sarake —', row_stock(pg2, '4000')['t'] == '—')
    pg2.click('#cancelBtn'); pg2.click('#tab-low'); check('Latausvirhe: Vähänä-viesti', 'ei saatu ladattua' in pg2.inner_text('#lowStockContent'))

    # 10b. Tapahtumapäivä (migraatio v5, 11.12.2026)
    import datetime
    TD = datetime.date.today(); YD = (TD - datetime.timedelta(days=1)).isoformat()
    pg5, errs5 = new_page(b)
    open_edit(pg5, 'rulla'); pg5.locator('#stockSection .stock-row', has_text='Hylly 1').get_by_role('button', name='Muuta').click()
    check('Päivä-kenttä, oletus tänään, max tänään', pg5.eval_on_selector('#stDay', 'e => [e.value, e.max]') == [TD.isoformat(), TD.isoformat()])
    check('Tänään → ei päivävaroitusta', not pg5.is_visible('.stock-daywarn'))
    pg5.eval_on_selector('#stDay', "(e, v) => { e.value = v; e.dispatchEvent(new Event('input')); }", YD)
    check('Mennyt päivä → varoitus näkyy', pg5.is_visible('.stock-daywarn') and 'Kirjataan päivälle' in pg5.inner_text('.stock-daywarn'), pg5.inner_text('.stock-daywarn'))
    check('Viitteen ehdotus menneen päivän kuukaudesta', pg5.get_attribute('#stRef', 'placeholder') == 'Inventaario %d/%d' % (int(YD[5:7]), int(YD[0:4])), pg5.get_attribute('#stRef', 'placeholder'))
    pg5.fill('#stQty', '12'); n0 = len(log(pg5)); pg5.click('#stSave'); pg5.wait_for_timeout(300)
    c = [x for x in log(pg5)[n0:] if x.get('rpc') == 'stock_count']
    check('Menneelle päivälle sama määrä kuin nyt sallitaan (vertailu on sen päivän saldoon)', c and c[0]['args'].get('p_happened_on') == YD, log(pg5)[n0:])
    pg5.locator('#stockSection .stock-row', has_text='Ei paikkaa').get_by_role('button', name='Muuta').click()
    pg5.eval_on_selector('#stDay', "(e, v) => { e.value = v; e.dispatchEvent(new Event('input')); }", YD)
    pg5.select_option('#stReason', 'myynti'); pg5.fill('#stQty', '1'); n0 = len(log(pg5)); pg5.click('#stSave'); pg5.wait_for_timeout(300)
    ins = [x for x in log(pg5)[n0:] if x.get('table') == 'stock_movements' and x.get('op') == 'insert']
    check('Myynti menneelle päivälle: happened_on kirjaukseen', ins and ins[0]['payload'][0].get('happened_on') == YD, ins)
    check('Toast kertoo päivän', '%d.%d.%d' % (int(YD[8:10]), int(YD[5:7]), int(YD[0:4])) in toast(pg5), toast(pg5))
    pg5.locator('#stockSection .stock-row', has_text='Hylly 1').get_by_role('button', name='Muuta').click()
    pg5.select_option('#stReason', 'myynti'); pg5.fill('#stQty', '1'); n0 = len(log(pg5)); pg5.click('#stSave'); pg5.wait_for_timeout(300)
    ins = [x for x in log(pg5)[n0:] if x.get('table') == 'stock_movements' and x.get('op') == 'insert']
    check('Oletuksena kirjaus tälle päivälle', ins and ins[0]['payload'][0].get('happened_on') == TD.isoformat(), ins)
    check('Päivätesti: ei JS-virheitä', not errs5, errs5)

    # 10c. Tyhjä hinta (11.12.2026 ilta): Sannan varastotuotteen nimenmuutos kaatui "null value in column price"
    pg6, errs6 = new_page(b)
    def prod6(code): return pg6.evaluate("(c)=>__DB.products.find(p=>p.code===c)", code)
    def ups(n0, op='update'): return [x for x in log(pg6)[n0:] if x.get('table') == 'products' and x.get('op') == op]
    open_edit(pg6, 'pala')
    check('Varastotuote ilman ostohintaa: hintakenttä tyhjä/0', pg6.input_value('#fOstohinta') == '' and pg6.input_value('#fActive') == 'stock_only', [pg6.input_value('#fOstohinta'), pg6.input_value('#fActive')])
    pg6.fill('#fName', 'Palosuojalevy 480x980mm Warma Steel'); n0 = len(log(pg6)); pg6.click('#saveBtn'); pg6.wait_for_timeout(300)
    u = ups(n0)
    check('Nimenmuutos ilman ostohintaa tallentuu, hinta 0 (ei null)', u and u[0]['payload']['price'] == 0 and u[0]['payload']['name'] == 'Palosuojalevy 480x980mm Warma Steel', u)
    check('Kannassa uusi nimi, ei virhettä', prod6('5017')['name'] == 'Palosuojalevy 480x980mm Warma Steel' and 'Virhe' not in toast(pg6) and 'null' not in toast(pg6), toast(pg6))
    open_edit(pg6, 'pala'); pg6.select_option('#fActive', 'active'); n0 = len(log(pg6)); pg6.click('#saveBtn'); pg6.wait_for_timeout(200)
    check('Aktiiviseksi ilman hintaa → selkokielinen ilmoitus, ei lähetetä', 'Anna ostohinta' in toast(pg6) and 'Varastotuote' in toast(pg6) and not ups(n0), toast(pg6))
    pg6.fill('#fOstohinta', '12,5'.replace(',', '.')); n0 = len(log(pg6)); pg6.click('#saveBtn'); ask(pg6, 'Tallenna ilman katetta'); pg6.wait_for_timeout(300)
    u = ups(n0)
    check('Ostohinnalla aktiiviseksi: hinta lasketaan (12.5) ja ostohinta tallentuu', u and abs(u[0]['payload']['price'] - 12.5) < 1e-9 and u[0]['payload']['ostohinta'] == 12.5 and u[0]['payload']['status'] == 'active', u)
    pg6.click('#newBtn'); pg6.select_option('#fCategory', 'Pienrauta'); pg6.fill('#fName', 'Hinnaton aktiivinen'); n0 = len(log(pg6)); pg6.click('#saveBtn'); pg6.wait_for_timeout(200)
    check('Uusi aktiivinen ilman hintaa → ilmoitus, ei lähetetä', 'Anna ostohinta' in toast(pg6) and not ups(n0, 'insert'), toast(pg6))
    pg6.select_option('#fActive', 'stock_only'); n0 = len(log(pg6)); pg6.click('#saveBtn'); pg6.wait_for_timeout(300)
    i = ups(n0, 'insert')
    check('Uusi varastotuote ilman hintaa → tallentuu hinnalla 0', i and i[0]['payload'][0]['price'] == 0 and i[0]['payload'][0]['status'] == 'stock_only', i)
    pg6.click('#cancelBtn')
    pg6.evaluate("""__FAILERR.products = { code: '23502', message: 'null value in column "unit" of relation "products" violates not-null constraint' }""")
    open_edit(pg6, 'vasta'); pg6.click('#saveBtn'); pg6.wait_for_timeout(200)
    check('Kannan pakollinen-virhe suomeksi', toast(pg6).startswith('Pakollinen tieto puuttuu: yksikkö'), toast(pg6))
    pg6.evaluate("__FAILERR.products = { code: 'XX000', message: 'jokin muu' }"); pg6.click('#saveBtn'); pg6.wait_for_timeout(200)
    check('Tuntematon kantavirhe: suomenkielinen ohje, ei teknistä tekstiä', 'Tallennus epäonnistui' in toast(pg6) and 'jokin muu' not in toast(pg6), toast(pg6))
    pg6.evaluate("__FAILERR = {}"); pg6.click('#cancelBtn')
    # CSV: hinnattomat rivit estävät tuonnin selkeällä viestillä
    pg6.click('#csvBtn')
    pg6.evaluate("parseCsv('code;name;price\\n5100;Kiuaskivi;\\n5101;Kivikori;12\\n', 'x.csv')")
    info = pg6.inner_text('#csvInfo')
    check('CSV: hinta puuttuu → viesti ja tuonti estetty', '1 riviltä puuttuu hinta' in info and '5100 Kiuaskivi' in info and pg6.is_disabled('#csvImportBtn'), info)
    pg6.evaluate("parseCsv('code;name;price\\n5100;Kiuaskivi;3\\n5101;Kivikori;12\\n', 'x.csv')")
    st = pg6.evaluate("[document.getElementById('csvInfo').textContent, document.getElementById('csvImportBtn').disabled]")
    check('CSV: kaikilla hinta → tuonti sallittu', st[0].startswith('Löydettiin 2 tuoteriviä.') and st[1] is False, st)
    n0 = len(log(pg6)); pg6.click('#csvImportBtn'); pg6.wait_for_timeout(300)
    i = [x for x in log(pg6)[n0:] if x.get('table') == 'products']
    check('CSV-tuonti lähettää hinnat', i and [r['price'] for r in i[0]['payload']] == [3, 12] and '2 tuotetta tuotu' in toast(pg6), [i, toast(pg6)])
    check('Hintatesti: ei JS-virheitä', not errs6, errs6)

    # 10a. Yksikkö säilyy muokattaessa (29.12.2026: "kpl" ei osunut valikon "Kpl"-arvoon → tallentui null)
    def unit_tests():
        q, e = new_page(b); q.set_default_timeout(3000)
        def save(unit):
            q.evaluate("(u) => { const p = allProducts.find(x => x.id === __IDS.P.rulla); p.unit = u; const d = __DB.products.find(x => x.id === p.id); if (d) d.unit = u; }", unit)
            open_edit(q, 'rulla'); shown = q.input_value('#fUnit'); n0 = len(log(q))
            q.click('#saveBtn'); q.wait_for_timeout(300)
            u = [x['payload'] for x in log(q)[n0:] if x.get('table') == 'products' and x.get('op') == 'update']
            return shown, (u[0].get('unit') if u else 'EI TALLENNETTU')
        for unit, want in [('kpl', 'Kpl'), ('Kpl', 'Kpl'), ('jm', 'jm'), ('m²', 'm²'), ('m', 'm'), ('rll', 'rll'), (None, None)]:
            got = save(unit); check(f'Yksikkö {unit!r} → tallentuu {want!r}', got == (want or '', want), got)
        save('rll'); open_edit(q, 'vasta')
        check('Yksikkö: edellisen tuotteen lisäyksikkö ei jää valikkoon', 'rll' not in q.eval_on_selector_all('#fUnit option', 'o => o.map(x => x.value)'))
        q.evaluate('closeModal()'); save('rll'); q.evaluate('openNew()')
        check('Yksikkö: uudella tuotteella tyhjä ja vakiovalikko', q.input_value('#fUnit') == '' and q.locator('#fUnit option').count() == 6)
        check('Yksikkö: ei JS-virheitä', not e, e); q.close()
    unit_tests()

    # 10b. Varastopaikan nimen korjaus paikkavalitsimesta (17.12.2026)
    def rename_tests():
        q, e = new_page(b); q.set_default_timeout(3000)
        ren = lambda n0: [x for x in log(q)[n0:] if x.get('table') == 'stock_locations' and x.get('op') == 'update']
        inp = '#stPanel .newloc input'; L1 = q.evaluate('__IDS.L1')
        open_edit(q, 'rulla'); q.click('#stAddLoc'); q.wait_for_timeout(50)
        check('Nimi: ei nappia ilman paikkaa', q.query_selector('#stPanel .locren') is not None and not q.is_visible('#stPanel .locren'))
        q.select_option('#stLocSel', L1); q.fill('#stQty', '4'); q.click('#stPanel .locren')
        check('Nimi: kenttä esitäytetty + selite', q.input_value(inp) == 'Hylly 1' and 'Nimi muuttuu kaikkialla' in q.inner_text('#stPanel') and q.is_visible('#stPanel button:has-text("Tallenna nimi")'))
        q.locator('#stPanel').scroll_into_view_if_needed(); q.screenshot(path=str(OUT / 'd_nimi.png'))
        q.fill(inp, 'hylly 10'); n0 = len(log(q)); q.press(inp, 'Enter'); q.wait_for_timeout(150)
        check('Nimi: toisen paikan nimi estetään', not ren(n0) and 'on jo olemassa' in q.inner_text('#stPanel'))
        q.fill(inp, 'Kierretankohylly <b>'); q.press(inp, 'Enter'); q.wait_for_timeout(200)
        check('Nimi: lähetetään vain nimi, ei kirjauksia', [x['payload'] for x in ren(n0)] == [{'name': 'Kierretankohylly <b>'}] and not [x for x in log(q)[n0:] if x.get('rpc') or x.get('table') == 'stock_movements'], log(q)[n0:])
        check('Nimi: paikka valittuna, määrä säilyy, esikatselu päivittyy', q.input_value('#stLocSel') == L1 and q.input_value('#stQty') == '4' and 'Kierretankohylly <b>: 12 → 16' in q.inner_text('#stPanel'), q.inner_text('#stPanel'))
        check('Nimi: tuoteikkunan paikkarivi päivittyy, ilmoitus', q.locator('#stockSection .stock-row', has_text='Kierretankohylly <b>').count() == 1 and q.locator('#stockSection .stock-row', has_text='Hylly 1').count() == 0 and 'Paikan nimi korjattu' in toast(q), sec(q))
        check('Nimi: Varasto-sarakkeen vihje päivittyy', q.evaluate("stockLocsText(allProducts.find(p => p.id === __IDS.P.rulla))").count('Kierretankohylly <b>: 12') == 1)
        q.click('#stSave'); q.wait_for_timeout(300)
        check('Nimi: kirjaus menee samaan paikkaan korjauksen jälkeen', [x['payload'][0]['location_id'] for x in log(q) if x.get('table') == 'stock_movements' and x.get('op') == 'insert'] == [L1] and 'Yhteensä 19 kpl' in sec(q), sec(q))
        q.click('#stAddLoc'); q.evaluate("__FAILERR.stock_locations = { code: '42501', message: 'permission denied' }")
        q.click('#stPanel .locren'); q.fill(inp, 'Toinen'); q.press(inp, 'Enter'); q.wait_for_timeout(150)
        check('Nimi: kantavirhe näkyy, kenttä jää auki, nimi ennallaan', q.input_value(inp) == 'Toinen' and q.evaluate("stockLocs.find(l => l.id === __IDS.L1).name") == 'Kierretankohylly <b>' and q.is_visible('#stPanel .newloc + * + .stock-err, #stPanel .stock-err'))
        q.evaluate("__FAILERR = {}"); q.press(inp, 'Escape')
        check('Nimi: Esc peruu, tuoteikkuna jää auki', not q.is_visible(inp) and q.is_visible('#stPanel'))
        check('Nimi: ei JS-virheitä', not e, e)
        m, e = new_page(b, width=390); open_edit(m, 'rulla'); m.click('#stAddLoc'); m.select_option('#stLocSel', m.evaluate('__IDS.L1')); m.locator('#stPanel').scroll_into_view_if_needed(); m.screenshot(path=str(OUT / 'm_nimi.png'))
        r = m.locator('#stPanel .locren').bounding_box(timeout=3000)
        check('Nimi mobiilissa: nappi mahtuu ruudulle', r and r['x'] + r['width'] <= 390 and m.evaluate('document.documentElement.scrollWidth') <= 390, r)
    try: rename_tests()
    except Exception as ex: check('Nimen korjaus -testit loppuun asti', False, ex)

    # 11. Mobiili 390 px
    pg3, errs3 = new_page(b, width=390)
    over = pg3.evaluate('document.documentElement.scrollWidth')
    check('Mobiili: ei vaakavieritystä sivulla', over <= 390, over)
    hr = pg3.evaluate("(()=>{const e=document.querySelector('.header-right');return [e.scrollWidth,e.clientWidth, getComputedStyle(e).overflowX]})()")
    check('Mobiili: yläpalkin napit vierivät', hr[2] == 'auto', hr)
    pg3.screenshot(path=str(OUT / 'm_list.png'))
    open_edit(pg3, 'rulla'); pg3.locator('#stockSection .stock-row', has_text='Hylly 1').get_by_role('button', name='Muuta').click()
    pg3.locator('#stockSection').scroll_into_view_if_needed(); pg3.wait_for_timeout(100)
    pg3.screenshot(path=str(OUT / 'm_modal.png'))
    pg3.get_by_role('button', name='Peruuta').first.click(); pg3.click('#stAddLoc'); pg3.wait_for_timeout(50)
    pg3.locator('#stPanel').scroll_into_view_if_needed(); pg3.screenshot(path=str(OUT / 'm_add.png'))
    check('Mobiili: ei JS-virheitä', not errs3, errs3)
    pg4, _ = new_page(b, width=1280); open_edit(pg4, 'rulla'); pg4.screenshot(path=str(OUT / 'd_modal.png'))
    b.close()
ok = sum(1 for _, k in results if k)
print(f"\n{ok}/{len(results)} OK  (kuvakaappaukset: {OUT})")
sys.exit(0 if ok == len(results) else 1)
