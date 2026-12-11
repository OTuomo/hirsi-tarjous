# print_varastoarvo.html:n selaintestit (11.12.2026): Playwright + mock-Supabase (mock-supabase.js).
# Ajo repon juuresta:  python3 tests/varastoarvo/test_varastoarvo.py
# Ei koske oikeaan kantaan: Supabase-kirjasto ja auth-guard.js korvataan testissä.
# Excel-tiedosto tarkistetaan openpyxl:llä (pip install openpyxl).
import sys, pathlib, json, re, zipfile, io, csv
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1] / 'orders'
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')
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

def new_page(b, width=1280, seed=None, fail=None):
    pg = b.new_page(viewport={'width': width, 'height': 900}, accept_downloads=True)
    pg.route('**/*', route)
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: (errs.append('dialog: ' + d.message), d.dismiss()))
    init = ''
    if seed is not None: init += 'window.__SEED=%s;' % json.dumps(seed)
    if fail: init += 'window.__PREFAIL=%s;' % json.dumps(fail)
    if init: pg.add_init_script(init)
    pg.goto('http://t.local/orders/print_varastoarvo.html')
    pg.wait_for_function("!document.getElementById('root').textContent.startsWith('Lasketaan')", timeout=5000)
    pg.wait_for_timeout(100)
    return pg, errs

norm = lambda s: s.replace(' ', ' ').replace(' ', ' ')
def text(pg, sel): return norm(pg.inner_text(sel)) if pg.query_selector(sel) else None
def row(pg, name):
    return pg.evaluate('''(n) => { const tr=[...document.querySelectorAll('#mainTable tbody tr[data-item]')].find(t=>t.cells[1].childNodes[0].textContent.trim()===n);
      return tr ? [...tr.cells].map(c=>c.innerText.replace(/\\u00a0/g,' ').trim()) : null; }''', name)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg, errs = new_page(b)
    # 1. Kokonaisarvo ja yhteenveto
    check('Kokonaisarvo 641,80 €', text(pg, '#totalVal') == '641,80 €', text(pg, '#totalVal'))
    check('Hinta puuttuu -varoitus: 4 nimikettä', 'Hinta puuttuu 4 nimikkeeltä' in (text(pg, '#missWarn') or ''), text(pg, '#missWarn'))
    check('Nimikkeitä hinnalla 6', '6 nimikettä hinnalla · 4 ilman hintaa' in text(pg, '.total-box'), text(pg, '.total-box'))
    # 2. Rivit ja hintasäännöt
    r = row(pg, 'Rullasalpa'); check('Rullasalpa 15 kpl × 4,27 = 64,05 €', r and r[2] == '15 kpl' and r[3] == '4,27 €/kpl' and r[4] == '64,05 €', r)
    r = row(pg, 'Ruuvi 5x50 (pkt)'); check('Pakkauskoko 10 → varoitus, arvo 40,00 €', r and 'Pakkauskoko 10 kpl' in r[1] and r[4] == '40,00 €', r)
    r = row(pg, 'Räystäspelti'); check('Pituustavara €/jm: 13,50 jm × 2,50 = 33,75 €', r and r[2] == '13,50 jm' and r[3] == '2,50 €/jm' and r[4] == '33,75 €' and '5 kpl' in r[1], r)
    r = row(pg, 'Karapuu 134'); check('Kuutiohintainen pituustavara: 0,075 m³ × 280 = 21,00 €', r and r[2] == '0,075 m³' and r[3] == '280,00 €/m³' and r[4] == '21,00 €' and 'aihiomitoista' in r[1], r)
    r = row(pg, '100x200'); check('Nippu: 1,560 m³ × 300 = 468,00 €, 2 nippua', r and r[2] == '1,560 m³' and r[3] == '300,00 €/m³' and r[4] == '468,00 €' and '2 nippua · 14 kpl · 78,0 jm' in r[1], r)
    r = row(pg, 'Testiruuvi <b>'); check('Oma nimike unit_cost 0,15 × 100 = 15,00 € (nimi ei HTML:ää)', r and r[3] == '0,15 €/kpl' and r[4] == '15,00 €', r)
    check('Nimen HTML ei suoritu', pg.query_selector('#mainTable b') is None)
    r = row(pg, 'Kiukaan asennusalusta Narvi'); check('Ostohinta null → puuttuu', r and r[3] == 'puuttuu' and r[4] == '—', r)
    r = row(pg, 'Mainoskynä'); check('Ostohinta 0 → puuttuu', r and r[3] == 'puuttuu', r)
    check('Saldoton tuote ei raportissa', row(pg, 'Ei saldoa') is None)
    # 3. Ryhmittely ja välisummat
    grps = pg.evaluate("[...document.querySelectorAll('#mainTable tr.grp')].map(t=>t.innerText.trim())")
    check('Kategoriajärjestys sort_orderin mukaan, Nipputavara ja Ei kategoriaa lopussa', grps == ['Höylätty', 'Pienrauta', 'Tarvikkeet', 'Kattotarvikkeet', 'Nipputavara', 'Ei kategoriaa'], grps)
    subs = pg.evaluate("[...document.querySelectorAll('#mainTable tr.sub')].map(t=>t.innerText.replace(/\\u00a0/g,' ').replace(/\\s+/g,' ').trim())")
    check('Välisumma Pienrauta 119,05 €', 'Pienrauta yhteensä 119,05 €' in subs, subs)
    check('Välisumma Nipputavara 468,00 €', 'Nipputavara yhteensä 468,00 €' in subs, subs)
    order = pg.evaluate("[...document.querySelectorAll('#mainTable tr[data-item]')].map(t=>t.cells[0].innerText.trim()+'|'+t.cells[1].childNodes[0].textContent.trim())")
    check('Pienraudassa koodilliset ensin koodijärjestyksessä', order.index('4000|Rullasalpa') < order.index('4010|Ruuvi 5x50 (pkt)') < order.index('|Testiruuvi <b>'), order)
    # 4. Hinta puuttuu -osio
    miss = text(pg, '#missing') or ''
    check('Hinta puuttuu (4) -otsikko', 'Hinta puuttuu (4)' in miss, miss)
    check('Linkitetty → ohje hinnastoon', 'Hinnasto → tuote 5004 → Ostohinta' in miss, miss)
    check('Oma pituustavara → ohje varastoon €/jm', 'Huopakaton räystäspelti → Ostohinta (€/jm)' in miss, miss)
    check('Nippu → €/m³ + hinnaston ehdokkaat samalla aihiomitalla (kumpi päin tahansa)', 'Ostohinta (€/m³)' in miss and '3059 Paneeli 17x169 270,00 €/m³' in miss and '3060 Piilupaneeli' in miss, miss)
    check('Nipun määrä m³:nä puutelistassa', '0,919 m³' in miss, miss)
    check('Ei sivuvirheitä', not errs, errs)
    check('Ei kirjoituksia kantaan', all(x.get('op', 'select') == 'select' for x in pg.evaluate('window.__LOG')), pg.evaluate('window.__LOG'))
    pg.screenshot(path=str(OUT / 'tyopoyta.png'), full_page=True)
    pg.pdf(path=str(OUT / 'tuloste.pdf'), format='A4', print_background=True)

    # 5. CSV
    with pg.expect_download() as d: pg.click('#btnCsv')
    dl = d.value; raw = pathlib.Path(dl.path()).read_bytes()
    check('CSV-nimi varaston_arvo_vvvv-kk-pp.csv', re.fullmatch(r'varaston_arvo_\d{4}-\d\d-\d\d\.csv', dl.suggested_filename), dl.suggested_filename)
    check('CSV alkaa UTF-8 BOM:lla', raw.startswith(b'\xef\xbb\xbf'))
    rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig')), delimiter=';'))
    check('CSV otsikkorivi', rows[0][:4] == ['Kategoria', 'Koodi', 'Nimike', 'Määrä'], rows[0])
    tot = [x for x in rows if x and x[0] == 'Yhteensä']
    check('CSV yhteensä 641,8 (desimaalipilkku)', tot and tot[0][7] == '641,8', tot)
    rr = [x for x in rows if len(x) > 2 and x[2] == '100x200']
    check('CSV nippurivi: 1,56 m³, 300, 468', rr and rr[0][3] == '1,56' and rr[0][4] == 'm³' and rr[0][5] == '300' and rr[0][7] == '468', rr)
    rr = [x for x in rows if len(x) > 2 and x[2] == 'Mainoskynä']
    check('CSV puuttuva hinta tyhjä + HINTA PUUTTUU', rr and rr[0][5] == '' and rr[0][7] == '' and 'HINTA PUUTTUU' in rr[0][8], rr)
    check('CSV rivejä 10 + otsikko + yhteensä', len([x for x in rows[1:] if x and x[0] not in ('Yhteensä', 'Saldo', 'Arvostus')]) == 10, len(rows))

    # 6. Excel
    with pg.expect_download() as d: pg.click('#btnXlsx')
    dl = d.value; xb = pathlib.Path(dl.path()).read_bytes()
    check('Excel-nimi .xlsx', dl.suggested_filename.endswith('.xlsx'), dl.suggested_filename)
    z = zipfile.ZipFile(io.BytesIO(xb)); check('xlsx-ZIP eheä (CRC)', z.testzip() is None)
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(xb))
        check('Välilehdet: Varaston arvo, Kategoriat, Hinta puuttuu', wb.sheetnames == ['Varaston arvo', 'Kategoriat', 'Hinta puuttuu'], wb.sheetnames)
        ws = wb['Varaston arvo']
        hdr = [c.value for c in ws[1]]
        check('Excel otsikot', hdr[:8] == ['Kategoria', 'Koodi', 'Nimike', 'Määrä', 'Yksikkö', 'Ostohinta alv 0 (€)', 'Hintayksikkö', 'Arvo alv 0 (€)'], hdr)
        data = {ws.cell(r, 3).value: r for r in range(2, ws.max_row + 1) if ws.cell(r, 3).value}
        r1 = data.get('Rullasalpa')
        check('Excel arvo on kaava D*F', r1 and ws.cell(r1, 8).value == f'=D{r1}*F{r1}', r1 and ws.cell(r1, 8).value)
        check('Excel määrä ja hinta numeroina', r1 and ws.cell(r1, 4).value == 15 and abs(ws.cell(r1, 6).value - 4.27) < 1e-9, r1 and (ws.cell(r1, 4).value, ws.cell(r1, 6).value))
        check('Excel euromuotoilu', r1 and '€' in ws.cell(r1, 8).number_format, r1 and ws.cell(r1, 8).number_format)
        tr = next((r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value == 'Yhteensä'), None)
        check('Excel yhteensä = SUM(H2:H11)', tr and ws.cell(tr, 8).value == '=SUM(H2:H11)', tr and ws.cell(tr, 8).value)
        # Laske kaavat itse: summa vastaa sivun summaa
        s = sum((ws.cell(r, 4).value or 0) * (ws.cell(r, 6).value or 0) for r in range(2, tr))
        check('Excelin kaavoista laskettu summa 641,80', abs(s - 641.80) < 0.005, s)
        mk = data.get('Mainoskynä'); check('Excel puuttuva hinta tyhjä', mk and ws.cell(mk, 6).value is None and ws.cell(mk, 8).value is None)
        wm = wb['Hinta puuttuu']; names = [wm.cell(r, 2).value for r in range(2, wm.max_row + 1)]
        check('Excel Hinta puuttuu -välilehdellä 4 nimikettä', len(names) == 4 and '25x175' in names, names)
        wc = wb['Kategoriat']; check('Excel Kategoriat: yhteensä-kaava', wc.cell(wc.max_row, 4).value == f'=SUM(D2:D{wc.max_row - 1})', wc.cell(wc.max_row, 4).value)
    except ImportError:
        check('openpyxl asennettu (pip install openpyxl)', False)
    check('Ei sivuvirheitä latausten jälkeen', not errs, errs)
    pg.close()

    # 7. Mobiili
    pg, errs = new_page(b, width=390)
    check('Mobiili: summa näkyy', text(pg, '#totalVal') == '641,80 €')
    tb = pg.evaluate("(()=>{const r=document.querySelector('.toolbar').getBoundingClientRect(); return [r.left, r.right]})()")
    check('Mobiili: työkalupalkki mahtuu ruutuun', tb[0] >= 0 and tb[1] <= 390, tb)
    pg.screenshot(path=str(OUT / 'mobiili.png'), full_page=True)
    pg.close()

    # 8. Latausvirhe
    pg, errs = new_page(b, fail={'products': True})
    check('Latausvirhe → viesti', 'Tietojen lataus epäonnistui' in text(pg, '#root'), text(pg, '#root'))
    check('Latausvirhe → lataukset pois käytöstä', pg.is_disabled('#btnXlsx') and pg.is_disabled('#btnCsv'))
    pg.close()

    # 9. Kategorioiden lataus epäonnistuu → raportti silti
    pg, errs = new_page(b, fail={'product_categories': True})
    check('Kategoriat puuttuvat → raportti toimii', text(pg, '#totalVal') == '641,80 €' and not errs, (text(pg, '#totalVal'), errs))
    pg.close()

    # 10. Tyhjä varasto
    pg, errs = new_page(b, seed={'stock_balance_lines': []})
    check('Tyhjä varasto → "Varastossa ei ole saldoa."', 'Varastossa ei ole saldoa.' in text(pg, '#root'))
    check('Tyhjä varasto → lataukset pois käytöstä', pg.is_disabled('#btnXlsx'))
    pg.close()

    # 11. Sivutus: yli 1000 saldoriviä
    I = 'bbbbbbbb-0000-4000-8000-00000000000a'
    many = [{'item_id': I, 'lot_id': None, 'length_mm': None, 'location_id': None, 'qty': 1, 'jm': None, 'm3': None} for _ in range(2300)]
    pg, errs = new_page(b, seed={'stock_balance_lines': many})
    check('Sivutus: 2300 riviä → 2300 kpl × 0,15 = 345,00 €', text(pg, '#totalVal') == '345,00 €', text(pg, '#totalVal'))
    check('Sivutus: 3 hakua saldoriveille', len([x for x in pg.evaluate('window.__LOG') if x.get('table') == 'stock_balance_lines']) == 3)
    pg.close()

    # 12. varasto.html linkittää raporttiin
    vs = (ROOT / 'varasto.html').read_text(encoding='utf-8')
    check('varasto.html: linkki raporttiin Niput- ja Kappaletavara-välilehdillä', vs.count('href="print_varastoarvo.html"') == 2)
    b.close()

ok = sum(1 for _, c in results if c)
print(f'\n{ok}/{len(results)} OK')
sys.exit(0 if ok == len(results) else 1)
