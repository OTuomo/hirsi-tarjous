# print_varastoarvo.html:n selaintestit (11.12.2026, migraatio v5): Playwright + mock-Supabase (mock-supabase.js).
# Ajo repon juuresta:  python3 tests/varastoarvo/test_varastoarvo.py
# Ei koske oikeaan kantaan: Supabase-kirjasto ja auth-guard.js korvataan testissä.
# Kiinteä data (value_lines_fixture.json) on tuotettu oikealla SQL-funktiolla: tests/kanta/test_v5.mjs --write-fixture
# Excel-tiedosto tarkistetaan openpyxl:llä (pip install openpyxl).
import os, sys, pathlib, json, re, zipfile, io, csv, datetime, copy
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')  # ORDERS_ROOT=<vanha orders-kansio> = negatiivinen kontrolli
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
FIXTURE = json.loads((HERE / 'value_lines_fixture.json').read_text(encoding='utf-8'))
TODAY = datetime.date.today()
YDAY = (TODAY - datetime.timedelta(days=1)).isoformat()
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

def wait_ready(pg):
    pg.wait_for_function("!document.getElementById('root').textContent.startsWith('Lasketaan')", timeout=5000)
    pg.wait_for_timeout(100)

def new_page(b, width=1280, query='', fixture=None, byday=None, fail=None, tables=None):
    ctx = b.new_context(viewport={'width': width, 'height': 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.route('**/*', route)
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: (errs.append('selaimen dialogi: ' + d.message), d.dismiss()))
    init = 'window.__FIXTURE=%s;' % json.dumps(FIXTURE if fixture is None else fixture)
    if byday: init += 'window.__BYDAY=%s;' % json.dumps(byday)
    if fail: init += 'window.__PREFAIL=%s;' % json.dumps(fail)
    if tables: init += 'window.__TABLES=%s;' % json.dumps(tables)
    pg.add_init_script(init)
    pg.goto('http://t.local/orders/print_varastoarvo.html' + query)
    wait_ready(pg)
    return pg, errs

norm = lambda s: s.replace(' ', ' ').replace(' ', ' ') if s is not None else None
def text(pg, sel): return norm(pg.inner_text(sel)) if pg.query_selector(sel) else None
def row(pg, name):
    return pg.evaluate('''(n) => { const tr=[...document.querySelectorAll('#mainTable tbody tr[data-item]')].find(t=>t.cells[1].childNodes[0].textContent.trim()===n);
      return tr ? [...tr.cells].map(c=>c.innerText.replace(/\\u00a0/g,' ').trim()) : null; }''', name)
def log(pg): return pg.evaluate('window.__LOG')

with sync_playwright() as p:
    b = p.chromium.launch()
    # ── 1. Tämän päivän arvo ───────────────────────────────────────────────
    pg, errs = new_page(b)
    check('Kokonaisarvo 641,80 €', text(pg, '#totalVal') == '641,80 €', text(pg, '#totalVal'))
    rpcs = [x for x in log(pg) if x.get('rpc')]
    check('Arvo haetaan kannasta tälle päivälle (stock_value_lines)', len(rpcs) == 1 and rpcs[0]['rpc'] == 'stock_value_lines' and rpcs[0]['args'].get('p_date') == TODAY.isoformat(), rpcs)
    check('Otsikossa saldo kellonajalla', re.search(r'Saldo\s+%s klo \d\d\.\d\d' % re.escape(fday(TODAY.isoformat())), text(pg, '.doc-meta') or ''), text(pg, '.doc-meta'))
    check('Hinta puuttuu -varoitus: 4 nimikettä', 'Hinta puuttuu 4 nimikkeeltä' in (text(pg, '#missWarn') or ''), text(pg, '#missWarn'))
    check('Nimikkeitä hinnalla 6', '6 nimikettä hinnalla · 4 ilman hintaa' in text(pg, '.total-box'), text(pg, '.total-box'))
    r = row(pg, 'Rullasalpa'); check('Rullasalpa 15 kpl × 4,27 = 64,05 €', r and r[2] == '15 kpl' and r[3] == '4,27 €/kpl' and r[4] == '64,05 €', r)
    r = row(pg, 'Ruuvi 5x50 (pkt)'); check('Pakkauskoko 10 → varoitus, arvo 40,00 €', r and 'Pakkauskoko 10 kpl' in r[1] and r[4] == '40,00 €', r)
    r = row(pg, 'Räystäspelti'); check('Pituustavara €/jm: 13,50 jm × 2,50 = 33,75 €', r and r[2] == '13,50 jm' and r[3] == '2,50 €/jm' and r[4] == '33,75 €' and '5 kpl' in r[1], r)
    r = row(pg, 'Karapuu 134'); check('Kuutiohintainen pituustavara: 0,075 m³ × 280 = 21,00 €', r and r[2] == '0,075 m³' and r[3] == '280,00 €/m³' and r[4] == '21,00 €' and 'aihiomitoista' in r[1], r)
    r = row(pg, '100x200'); check('Nippu: 1,560 m³ × 300 = 468,00 €, 2 nippua', r and r[2] == '1,560 m³' and r[3] == '300,00 €/m³' and r[4] == '468,00 €' and '2 nippua · 14 kpl · 78,0 jm' in r[1], r)
    r = row(pg, 'Testiruuvi <b>'); check('Oma nimike 0,15 × 100 = 15,00 € (nimi ei HTML:ää)', r and r[3] == '0,15 €/kpl' and r[4] == '15,00 €', r)
    check('Nimen HTML ei suoritu', pg.query_selector('#mainTable b') is None)
    r = row(pg, 'Mainoskynä'); check('Ostohinta 0 → puuttuu', r and r[3] == 'puuttuu' and r[4] == '—', r)
    grps = pg.evaluate("[...document.querySelectorAll('#mainTable tr.grp')].map(t=>t.innerText.trim())")
    check('Kategoriajärjestys, Nipputavara ja Ei kategoriaa lopussa', grps == ['Höylätty', 'Pienrauta', 'Tarvikkeet', 'Kattotarvikkeet', 'Nipputavara', 'Ei kategoriaa'], grps)
    subs = pg.evaluate("[...document.querySelectorAll('#mainTable tr.sub')].map(t=>t.innerText.replace(/\\u00a0/g,' ').replace(/\\s+/g,' ').trim())")
    check('Välisummat Pienrauta 119,05 € ja Nipputavara 468,00 €', 'Pienrauta yhteensä 119,05 €' in subs and 'Nipputavara yhteensä 468,00 €' in subs, subs)
    miss = text(pg, '#missing') or ''
    check('Hinta puuttuu -lista ohjeineen ja nipun ehdokkaineen', 'Hinta puuttuu (4)' in miss and 'Hinnasto → tuote 5004 → Ostohinta' in miss and 'Huopakaton räystäspelti → Ostohinta (€/jm)' in miss and '3059 Paneeli 17x169 270,00 €/m³' in miss, miss)
    check('Lukitse-nappi näkyy tämän päivän kohdalla', pg.is_visible('#btnLock') and fday(TODAY.isoformat()) in pg.inner_text('#btnLock'))
    check('Avaa lukitus -nappi ei näy', not pg.is_visible('#btnUnlock'))
    check('Ei lukituksia → lista piilossa', not pg.is_visible('#locks'))
    check('Ei kirjoituksia kantaan latauksessa', all(x.get('op', 'select') == 'select' for x in log(pg) if 'table' in x))
    # Tämän päivän lukitus: varoitus, peruutus
    pg.click('#btnLock')
    mtxt = text(pg, '#modalBox') or ''
    check('Lukitusikkuna: summa ja puuttuvat hinnat', '641,80 €' in mtxt and 'Hinta puuttuu 4 nimikkeeltä' in mtxt, mtxt)
    check('Tämän päivän lukitus varoittaa', 'Lukitset tämän päivän' in mtxt, mtxt)
    check('Lukitse-nappi pois käytöstä ennen vahvistusta', pg.is_disabled('#lockGo'))
    pg.click('#lockCancel')
    check('Peruuta sulkee ikkunan eikä lukitse', not pg.is_visible('#modal') and not any(x.get('rpc') == 'stock_lock_inventory' for x in log(pg)))
    # CSV + Excel
    with pg.expect_download() as d: pg.click('#btnCsv')
    dl = d.value; raw = pathlib.Path(dl.path()).read_bytes()
    check('CSV-nimi varaston_arvo_<päivä>.csv', dl.suggested_filename == 'varaston_arvo_%s.csv' % TODAY.isoformat(), dl.suggested_filename)
    rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig')), delimiter=';'))
    tot = [x for x in rows if x and x[0] == 'Yhteensä']
    check('CSV: BOM, otsikot ja yhteensä 641,8', raw.startswith(b'\xef\xbb\xbf') and rows[0][:4] == ['Kategoria', 'Koodi', 'Nimike', 'Määrä'] and tot and tot[0][7] == '641,8', (rows[0], tot))
    check('CSV: saldon ajankohta mukana', any(x and x[0] == 'Saldo' for x in rows))
    with pg.expect_download() as d: pg.click('#btnXlsx')
    dl = d.value; xb = pathlib.Path(dl.path()).read_bytes()
    check('xlsx-ZIP eheä', zipfile.ZipFile(io.BytesIO(xb)).testzip() is None)
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(xb)); ws = wb['Varaston arvo']
        data = {ws.cell(r, 3).value: r for r in range(2, ws.max_row + 1) if ws.cell(r, 3).value}
        r1 = data.get('Rullasalpa'); tr = next((r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value == 'Yhteensä'), None)
        check('Excel: välilehdet, kaava D*F ja SUM', wb.sheetnames == ['Varaston arvo', 'Kategoriat', 'Hinta puuttuu'] and ws.cell(r1, 8).value == f'=D{r1}*F{r1}' and ws.cell(tr, 8).value == '=SUM(H2:H11)', (wb.sheetnames, ws.cell(r1, 8).value, tr and ws.cell(tr, 8).value))
        s = sum((ws.cell(r, 4).value or 0) * (ws.cell(r, 6).value or 0) for r in range(2, tr))
        check('Excelin kaavoista laskettu summa 641,80', abs(s - 641.80) < 0.005, s)
        wm = wb['Hinta puuttuu']; check('Excel: Hinta puuttuu -välilehdellä 4 nimikettä', wm.max_row == 5, wm.max_row)
    except ImportError:
        check('openpyxl asennettu (pip install openpyxl)', False)
    check('Ei sivuvirheitä (tänään)', not errs, errs)
    pg.screenshot(path=str(OUT / 'tyopoyta.png'), full_page=True)
    pg.pdf(path=str(OUT / 'tuloste.pdf'), format='A4', print_background=True)
    pg.context.close()

    # ── 2. Menneen päivän arvo ja lukitus ──────────────────────────────────
    yfix = copy.deepcopy(FIXTURE)
    for x in yfix:
        if x['item_name'] == 'Rullasalpa': x['qty'] = 10; x['amount'] = 10; x['value'] = 42.7
    pg, errs = new_page(b, query='?pvm=' + YDAY, byday={YDAY: yfix})
    rpcs = [x for x in log(pg) if x.get('rpc')]
    check('Mennyt päivä: stock_value_lines(päivä)', rpcs and rpcs[0]['args'].get('p_date') == YDAY, rpcs)
    check('Mennyt päivä: summa sen päivän saldosta (641,80 − 21,35)', text(pg, '#totalVal') == '620,45 €', text(pg, '#totalVal'))
    check('Mennyt päivä: otsikossa "päivän lopussa"', fday(YDAY) + ' päivän lopussa' in (text(pg, '.doc-meta') or ''), text(pg, '.doc-meta'))
    check('Mennyt päivä: huomautus nykyisistä hinnoista', 'hinnat ovat nykyiset' in (text(pg, '.note') or ''), text(pg, '.note'))
    check('Päivävalitsimessa valittu päivä, max tänään', pg.eval_on_selector('#dayInput', 'e => e.value') == YDAY and pg.eval_on_selector('#dayInput', 'e => e.max') == TODAY.isoformat())
    pg.click('#btnLock'); mtxt = text(pg, '#modalBox') or ''
    check('Menneen päivän lukitus: ei tämän päivän varoitusta', 'Lukitset tämän päivän' not in mtxt and '620,45 €' in mtxt, mtxt)
    pg.check('#lockOk'); pg.fill('#lockNote', 'Tilinpäätösinventaario <testi>')
    check('Vahvistus ottaa Lukitse-napin käyttöön', not pg.is_disabled('#lockGo'))
    pg.click('#lockGo')
    pg.wait_for_url(re.compile(r'lukitus='), timeout=5000); wait_ready(pg)
    lock_url = pg.url
    check('Lukituksen jälkeen siirrytään lukittuun raporttiin', 'LUKITTU INVENTAARIO' in (text(pg, '.doc-title') or ''), text(pg, '.doc-title'))
    check('Lukittu summa 620,45 €', text(pg, '#totalVal') == '620,45 €', text(pg, '#totalVal'))
    check('Lukittu: vihreä huomautus + huomautusteksti (ei HTML:ää)', 'Lukittu inventaario.' in (text(pg, '.lock-ok') or '') and 'Tilinpäätösinventaario <testi>' in (text(pg, '.lock-ok') or ''), text(pg, '.lock-ok'))
    check('Lukittu: otsikossa päivä ja tila', fday(YDAY) in text(pg, '.doc-meta') and 'Voimassa' in text(pg, '.doc-meta'), text(pg, '.doc-meta'))
    check('Lukittu: rivit lukitusta (Rullasalpa 10 kpl)', (row(pg, 'Rullasalpa') or [None, None, ''])[2] == '10 kpl', row(pg, 'Rullasalpa'))
    check('Lukittu: puutelistassa ohje muodostetaan', 'Hinnasto → tuote 5004 → Ostohinta' in (text(pg, '#missing') or '') and 'avaa lukitus' in (text(pg, '#missing') or ''), text(pg, '#missing'))
    check('Lukittu: Avaa lukitus näkyy, Lukitse ja päivävalitsin eivät', pg.is_visible('#btnUnlock') and not pg.is_visible('#btnLock') and not pg.is_visible('#dayCtl'))
    check('Lukitut inventaariot -lista: 1 voimassa', 'Voimassa' in (text(pg, '#locks') or '') and (text(pg, '#locks') or '').count('Avaa raportti') == 1, text(pg, '#locks'))
    with pg.expect_download() as d: pg.click('#btnXlsx')
    check('Lukitun Excelin nimi inventaario_<päivä>_lukittu.xlsx', d.value.suggested_filename == 'inventaario_%s_lukittu.xlsx' % YDAY, d.value.suggested_filename)
    with pg.expect_download() as d: pg.click('#btnCsv')
    rows = list(csv.reader(io.StringIO(pathlib.Path(d.value.path()).read_bytes().decode('utf-8-sig')), delimiter=';'))
    check('Lukitun CSV:n metatiedot', any(x and x[0] == 'Lukittu inventaario' for x in rows) and any(x and x[0] == 'Tila' and x[1] == 'Voimassa' for x in rows), rows[-6:])
    pg.screenshot(path=str(OUT / 'lukittu.png'), full_page=True)
    check('Ei sivuvirheitä (lukitus)', not errs, errs)
    # Uudelleenlukitus samalle päivälle
    pg.goto('http://t.local/orders/print_varastoarvo.html?pvm=' + YDAY); wait_ready(pg)
    pg.click('#btnLock')
    check('Uudelleenlukitus varoittaa olemassa olevasta lukituksesta', 'Tälle päivälle on jo lukitus' in (text(pg, '#modalBox') or ''))
    pg.check('#lockOk'); pg.click('#lockGo'); pg.wait_for_url(re.compile(r'lukitus='), timeout=5000); wait_ready(pg)
    new_url = pg.url
    lt = text(pg, '#locks') or ''
    check('Lista: uusi voimassa + vanha korvattu', 'Voimassa' in lt and 'Korvattu' in lt and lt.count('Avaa raportti') == 2, lt)
    pg.goto(lock_url); wait_ready(pg)
    check('Vanha lukitus: KORVATTU-banneri, ei avausta', 'KORVATTU' in (text(pg, '.lock-banner') or '') and not pg.is_visible('#btnUnlock'), text(pg, '.lock-banner'))
    # Avaus
    pg.goto(new_url); wait_ready(pg)
    pg.click('#btnUnlock')
    check('Avaus: nappi pois käytöstä ilman syytä', pg.is_disabled('#unlockGo'))
    pg.fill('#unlockReason', 'ab'); check('Avaus: 2 merkkiä ei riitä', pg.is_disabled('#unlockGo'))
    pg.fill('#unlockReason', 'Kylmähallista löytyi lava')
    with pg.expect_navigation(): pg.click('#unlockGo')
    wait_ready(pg)
    check('Avattu: banneri syineen, avausnappi pois', 'AVATTU' in (text(pg, '.lock-banner') or '') and 'Kylmähallista löytyi lava' in (text(pg, '.lock-banner') or '') and not pg.is_visible('#btnUnlock'), text(pg, '.lock-banner'))
    check('Ei sivuvirheitä (avaus)', not errs, errs)
    pg.context.close()

    # ── 3. Virheet ja reunat ───────────────────────────────────────────────
    pg, errs = new_page(b, fail={'stock_lock_inventory': True}, query='?pvm=' + YDAY)
    pg.click('#btnLock'); pg.check('#lockOk'); pg.click('#lockGo'); pg.wait_for_timeout(300)
    check('Lukitusvirhe näkyy ikkunassa, ei siirrytä', 'migraatio v5' in (text(pg, '#lockErr') or '') and 'lukitus=' not in pg.url, text(pg, '#lockErr'))
    pg.context.close()
    pg, errs = new_page(b, query='?pvm=2099-01-01')
    check('Tuleva päivä osoitteessa → virheilmoitus', 'Virheellinen päivä' in text(pg, '#root'), text(pg, '#root'))
    pg.context.close()
    pg, errs = new_page(b, query='?lukitus=ei-uuid')
    check('Virheellinen lukitustunniste → virheilmoitus', 'Virheellinen lukituksen tunniste' in text(pg, '#root'))
    pg.context.close()
    pg, errs = new_page(b, query='?lukitus=11111111-1111-4111-8111-111111111111')
    check('Tuntematon lukitus → "ei löytynyt"', 'Lukitusta ei löytynyt' in text(pg, '#root'), text(pg, '#root'))
    pg.context.close()
    pg, errs = new_page(b, fail={'stock_value_lines': True})
    check('Arvon latausvirhe → selkeä viesti, lataukset pois', 'migraatio v5' in text(pg, '#root') and pg.is_disabled('#btnXlsx'), text(pg, '#root'))
    pg.context.close()
    pg, errs = new_page(b, fixture=[])
    check('Tyhjä varasto → "Varastossa ei ole saldoa."', 'Varastossa ei ole saldoa.' in text(pg, '#root') and pg.is_disabled('#btnCsv'))
    pg.context.close()
    pg, errs = new_page(b, fail={'product_categories': True})
    check('Kategoriat puuttuvat → raportti toimii', text(pg, '#totalVal') == '641,80 €' and not errs, (text(pg, '#totalVal'), errs))
    pg.context.close()
    pg, errs = new_page(b)
    pg.eval_on_selector('#dayInput', "(e, v) => { e.value = v; e.dispatchEvent(new Event('change')); }", YDAY)
    pg.wait_for_url(re.compile(r'pvm=' + YDAY), timeout=5000)
    check('Päivän vaihto → ?pvm=', ('pvm=' + YDAY) in pg.url)
    pg.context.close()
    # Mobiili
    pg, errs = new_page(b, width=390)
    check('Mobiili: summa näkyy', text(pg, '#totalVal') == '641,80 €')
    tb = pg.evaluate("(()=>{const r=document.querySelector('.toolbar').getBoundingClientRect(); return [r.left, r.right]})()")
    check('Mobiili: työkalupalkki mahtuu ruutuun', tb[0] >= 0 and tb[1] <= 390, tb)
    pg.screenshot(path=str(OUT / 'mobiili.png'), full_page=True)
    pg.context.close()
    # ── 4. Tarkistuslista lukitusikkunassa (29.12.2026) ───────────────────
    def checklist():
        def items(n): return [{'id': 'i%d' % i, 'name': 'Laskematon %d' % i, 'kind': 'piece', 'product_id': None, 'active': True} for i in range(n)]
        base = items(7) + [{'id': 'h', 'name': 'Piilotettu tuote', 'kind': 'piece', 'product_id': 'ph', 'active': True},
            {'id': 'z', 'name': 'Nollarivillinen', 'kind': 'piece', 'product_id': None, 'active': True},
            {'id': 'o', 'name': 'Poistettu', 'kind': 'piece', 'product_id': None, 'active': False},
            {'id': 'n', 'name': '100x200', 'kind': 'lot_length', 'product_id': None, 'active': True}]
        t = {'stock_items': base, 'stock_balances': [{'item_id': 'z'}], 'products': [{'id': 'ph', 'code': '1', 'status': 'hidden'}], 'stock_lots': []}
        fx = copy.deepcopy(FIXTURE)
        for x in fx:
            if x['item_name'] == 'Rullasalpa': x.update(code='5101', item_name='Tiivistenauha', unit='jm', basis='jm', qty=11, amount=11, unit_price=0.19, value=2.09)
        def box(pg): return norm(pg.inner_text('#lockChecks'))
        pg, errs = new_page(b, fixture=fx, tables=t, query='?pvm=' + YDAY)
        first = norm(pg.evaluate("(() => { document.getElementById('btnLock').click(); return document.getElementById('lockChecks').innerText; })()"))
        check('Lista: ikkuna heti, "Tarkistetaan…"', 'Tarkista ennen lukitusta' in first and 'Tarkistetaan…' in first, first)
        check('Lista: fokus Peruuta', pg.evaluate("document.activeElement.id") == 'lockCancel')
        pg.wait_for_timeout(300); m = box(pg)
        check('Lista: hinta puuttuu 4, aiempi teksti ja esimerkit', 'Hinta puuttuu 4 nimikkeeltä' in m and 'Täydennä hinnat ensin' in m and '5004 Kiukaan' in m, m)
        check('Lista: määrä kirjaamatta 7, 5 esimerkkiä + ja 2 muuta', 'Määrä kirjaamatta 7' in m and 'ja 2 muuta' in m and 'Laskematon 4' in m and 'Laskematon 5' not in m and not any(x in m for x in ['Piilotettu tuote', 'Nollarivillinen', 'Poistettu']), m)
        check('Lista: nippuvaroitus', 'Yhtään nippua ei ole kirjattu. Puutavara puuttuu arvosta.' in m, m)
        check('Lista: pieni arvo', 'Tarkista yksikkö: 5101 Tiivistenauha, 11 jm = 2,09 €' in m, m)
        check('Lista: suurimmat rivit 5, suurin ensin', 'Suurimmat rivit\n100x200 468,00 €' in m and len(m.split('Suurimmat rivit')[1].strip().split('\n')) == 5, m)
        check('Lista: olemassa olevat ehdot ennallaan (rasti)', pg.is_disabled('#lockGo'))
        pg.screenshot(path=str(OUT / 'tarkistuslista.png'))
        n0 = len(log(pg)); pg.check('#lockOk'); check('Lista ei estä lukitusta', not pg.is_disabled('#lockGo'))
        pg.click('#lockGo'); pg.wait_for_url(re.compile('lukitus='), timeout=5000)
        check('Lista: ei sivuvirheitä', not errs, errs); pg.context.close()
        t2 = {'stock_items': base[-1:], 'stock_balances': [], 'products': [], 'stock_lots': [{'id': 'l1', 'deleted_at': None}, {'id': 'l2', 'deleted_at': '2026-01-01'}]}
        pg, errs = new_page(b, tables=t2); pg.click('#btnLock'); pg.wait_for_timeout(300); m = box(pg)
        check('Lista: ✓-rivit (nippu, määrät); poistettu nippu ei mukana', '✓ 1 nippu kirjattu.' in m and '✓ Kaikkien nimikkeiden määrä on kirjattu.' in m and '✓ Ei epäilyttävän pieniä arvoja.' in m, m)
        check('Lista: tämän päivän varoitus ennallaan', 'Lukitset tämän päivän' in text(pg, '#modalBox')); pg.context.close()
        pg, errs = new_page(b, fail={'stock_balances': True}, query='?pvm=' + YDAY); pg.click('#btnLock'); pg.wait_for_timeout(300)
        check('Lista: haku epäonnistuu → viesti', 'Tarkistusta ei voitu tehdä kokonaan' in box(pg) and 'määrä on kirjattu' not in box(pg), box(pg))
        pg.check('#lockOk'); pg.click('#lockGo'); pg.wait_for_url(re.compile('lukitus='), timeout=5000)
        check('Lista: haku epäonnistuu → lukitus toimii', 'lukitus=' in pg.url and not errs, errs); pg.context.close()
        pg, errs = new_page(b, width=390, fixture=fx, tables=t); pg.click('#btnLock'); pg.wait_for_timeout(300)
        pg.screenshot(path=str(OUT / 'm_tarkistuslista.png'))
        check('Lista mobiili: ei vaakavieritystä', pg.evaluate("(() => { const x = document.getElementById('modalBox'); return x.scrollWidth <= x.clientWidth + 1 && x.getBoundingClientRect().right <= 390; })()"))
        pg.locator('#lockGo').scroll_into_view_if_needed(); r = pg.locator('#lockGo').bounding_box()
        check('Lista mobiili: napit saavutettavissa vierittämällä', r and r['y'] >= 0 and r['y'] + r['height'] <= 900, r)
        pg.screenshot(path=str(OUT / 'm_tarkistuslista_napit.png')); pg.context.close()
    try: checklist()
    except Exception as ex: check('Tarkistuslistan testit loppuun asti', False, str(ex)[:500])

    vs = (ROOT / 'varasto.html').read_text(encoding='utf-8')
    hdr = vs[vs.index('<div class="header-right">'):vs.index('</header>')]
    check('varasto.html: linkki raporttiin yläpalkissa (näkyy kaikilla välilehdillä), ei tuplana', vs.count('href="print_varastoarvo.html"') == 1 and 'print_varastoarvo.html' in hdr, hdr)
    b.close()

ok = sum(1 for _, c in results if c)
print(f'\n{ok}/{len(results)} OK')
sys.exit(0 if ok == len(results) else 1)
