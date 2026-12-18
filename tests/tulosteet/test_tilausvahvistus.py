# TILAUSVAHVISTUS-tulosteen testit (print_quote.html?doc=tilaus, &oma=1, tarjous &sovitut=1) + tarvikelistan otsikko ja escape.
# Playwright + Mock (mock_rest.py) — oikeaan kantaan ei kosketa. Ajo repon juuresta: python3 tests/tulosteet/test_tilausvahvistus.py
# Negatiivinen kontrolli: ORDERS_ROOT=<vanha orders-kansio> python3 tests/tulosteet/test_tilausvahvistus.py  (pitää kaatua)
# Kuvat ja PDF:t: tests/tulosteet/out/ (ei repossa)
import os, sys, pathlib, re, subprocess, tempfile
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from fixtures import *; from mock_rest import Mock
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders'); OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
L = json.dumps
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '\n    ' + str(info)[:1200]))

AGREED = [
    {'h': 'Toimitukseen kuuluu', 'out': False, 'rows': ['Sauna 4x4 m', 'Ovi & ikkuna "A"']},
    {'h': 'Toimitukseen ei kuulu', 'out': True, 'rows': ['Perustukset', 'Sähkötyöt']},
    {'h': 'TYHJÄ-RYHMÄ-OTSIKKO', 'out': False, 'rows': ['', '   ']},
    {'h': '', 'out': False, 'rows': ['Ilman otsikkoa oleva rivi']},
]
NOTE2 = 'SALAINEN-HUOMIO-XYZ laskutus vasta tammikuussa\nToinen rivi: ÄLÄ KERRO ASIAKKAALLE'
def Q(**kw):
    base = dict(status='ORDERED', agreed_items=AGREED, order_confirmed_on='2026-12-10', internal_note=NOTE2, delivery_week='2027-05')
    base.update(kw); return quote(**base)

def _hook(t, v, tb):   # vanha koodi voi kaataa testin kesken: raportoidaan se virheenä
    res.append(False); print('FAIL poikkeus: ' + repr(v)[:300]); print(f'\n{sum(res)}/{len(res)} OK (keskeytyi)'); os._exit(1)
sys.excepthook = _hook
b = None
def page(url, q, vp=(1000, 1200), extra=None, **mk):
    ctx = b.new_context(viewport={'width': vp[0], 'height': vp[1]}); pg = ctx.new_page(); pg.errs = []; pg.cons = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('console', lambda m: pg.cons.append(m.text))
    db = {'quotes': [q], 'customers': [CUST, CUST2]}; db.update(extra or {})
    pg.mock = Mock(ROOT, db); pg.route('**/*', pg.mock.route)
    pg.goto('http://t.local/orders/' + url); pg.wait_for_selector('.page-wrap', timeout=5000); pg._ctx = ctx
    return pg
T = lambda pg, sel: pg.evaluate("s => { const e = document.querySelector(s); return e ? e.innerText : '' }", sel)
ALL = lambda pg, sel: pg.evaluate("s => [...document.querySelectorAll(s)].map(e => e.innerText)", sel)
ROOTHTML = lambda pg: pg.evaluate("() => document.title + '\\n' + document.getElementById('root').innerHTML")
def pdf_pages(pg):
    data = pg.pdf(format='A4', print_background=True)
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / 'x.pdf'; f.write_bytes(data)
        n = len(re.findall(rb'/Type\s*/Page[^s]', data)); pages = []
        for i in range(1, n + 1):
            pages.append(subprocess.run(['pdftotext', '-f', str(i), '-l', str(i), '-layout', str(f), '-'], capture_output=True, text=True).stdout)
    return data, pages
norm = lambda s: re.sub(r'\s+', ' ', s)
def totals(pg): return (T(pg, '.summary-box'), T(pg, '.summary-top'))

with sync_playwright() as p:
    b = p.chromium.launch()
    base = 'print_quote.html?id=q1'
    # ---------- ASIAKKAAN VERSIO ----------
    pg = page(base + '&doc=tilaus', Q()); errs = pg.errs
    check('asiakas: otsikko TILAUSVAHVISTUS ilman alaotsikkoa', T(pg, '.doc-title') == 'TILAUSVAHVISTUS' and pg.query_selector('.doc-title .sub') is None, T(pg, '.doc-title'))
    check('asiakas: document.title', pg.title() == 'Tilausvahvistus — Okkosen Puutuote', pg.title())
    meta = T(pg, '.doc-meta')
    check('asiakas: numerokenttä Tilausnumero (otsake ja alatunniste)', 'Tilausnumero' in meta and 'Tarjousnumero' not in meta and 'Tilausnumero 2026-199' in T(pg, '.doc-footer'), (meta, T(pg, '.doc-footer')))
    check('asiakas: toimitusviikko ja "Tilaus vahvistettu" 10.12.2026', 'Toimitusviikko' in meta and 'Tilaus vahvistettu' in meta and '10.12.2026' in meta, meta)
    check('asiakas: ei tarjouksen antopäivää eikä voimassaoloa', 'Tarjouksen antopäivä' not in meta and 'Tarjous voimassa' not in meta and 'Päivämäärä' not in meta, meta)
    check('asiakas: johdanto', 'Kiitämme tilauksestanne. Vahvistamme tilauksen seuraavasti:' == T(pg, '.intro-text'), T(pg, '.intro-text'))
    check('asiakas: päätösteksti loppusummien ja footer_textin jälkeen', T(pg, '.closing-text') == 'Tarkistattehan, että tiedot vastaavat sovittua. Jos jokin poikkeaa, olkaa heti yhteydessä myyntiin.'
          and pg.evaluate("() => { const a = document.querySelector('.footer-text'), c = document.querySelector('.closing-text'), s = document.querySelector('.summary-box'); return !!(a.compareDocumentPosition(c) & 4) && !!(s.compareDocumentPosition(a) & 4); }"))
    check('asiakas: footer_text mukana sellaisenaan', 'Tarjous EI sisällä seuraavia:' in T(pg, '.footer-text') and '- sähkötyöt & LVI' in T(pg, '.footer-text'), T(pg, '.footer-text'))
    check('asiakas: sovittu-laatikon otsikko', T(pg, '.agreed-title') == 'SOVITTU ASIAKKAAN KANSSA', T(pg, '.agreed-title'))
    heads = ALL(pg, '.agreed-h')
    check('asiakas: ryhmien otsikot, tyhjä ryhmä ei tulostu', heads == ['Toimitukseen kuuluu', 'Toimitukseen ei kuulu'] and 'TYHJÄ-RYHMÄ-OTSIKKO' not in pg.content(), heads)
    check('asiakas: normaalirivit pallukkalistana, ei valintaruutuja', pg.evaluate("() => [...document.querySelectorAll('.agreed-row:not(.out) .mk')].map(e => e.innerText)") == ['•', '•', '•'] and pg.query_selector('.agreed-box .chk') is None)
    check('asiakas: "ei kuulu" -rivit ✕-merkillä', pg.evaluate("() => [...document.querySelectorAll('.agreed-row.out .mk')].map(e => e.innerText)") == ['✕', '✕'] and ALL(pg, '.agreed-row.out .tx') == ['Perustukset', 'Sähkötyöt'])
    check('asiakas: otsikoton ryhmä tulostuu (rivi ilman otsikkoa)', 'Ilman otsikkoa oleva rivi' in T(pg, '.agreed-box'))
    check('asiakas: laatikko johdannon jälkeen ja tuotetaulukon edellä', pg.evaluate("() => { const i = document.querySelector('.intro-text'), a = document.querySelector('.agreed-box'), t = document.querySelector('.product-table'); return !!(i.compareDocumentPosition(a) & 4) && !!(a.compareDocumentPosition(t) & 4); }"))
    prod_text = T(pg, '.product-table tbody')
    rows_txt = pg.evaluate("() => [...document.querySelectorAll('.product-table > tbody > tr:not(.summary-row):not(.section-hdr)')].map(r => r.innerText)")
    # Määrät (Tuomo 18.12.): asiakkaan versiossa oletuksena näkyvissä, ei hintoja, ei Toimitettu-ruutua.
    check('asiakas: tuoterivit määrineen, ei hintoja', len(rows_txt) == 4 and not any('€' in r for r in rows_txt) and '415' in prod_text and 'jm' in prod_text, rows_txt)
    th_a = T(pg, 'thead')
    check('asiakas: otsakkeessa Määrä ja Yksikkö, ei Toimitettu/hintasarakkeita', 'Määrä' in th_a and 'Yksikkö' in th_a and not any(x in th_a for x in ('Toimitettu', 'Alv 0%', 'Rivihinta')), th_a)
    check('asiakas: ei Toimitettu-ruutuja tuoteriveillä', pg.query_selector('.product-table .chk') is None)
    check('asiakas: osio-otsikon colspan kattaa kaikki sarakkeet', pg.evaluate("() => document.querySelector('.section-hdr td').colSpan === document.querySelectorAll('thead th').length"))
    check('asiakas: ei puhelinta, ei Sisäinen huomio -laatikkoa, ei allekirjoitusriviä eikä Malli-nimeä',
          '040-1112223' not in T(pg, '#root') and pg.query_selector('.internal-box') is None and 'Allekirjoitus' not in T(pg, '#root') and 'Malli:' not in T(pg, '#root'))
    n_cust = totals(pg)
    # SISÄINEN HUOMIO: ei missään muodossa
    html = pg.content(); full = pg.evaluate("() => document.documentElement.outerHTML")
    comments = pg.evaluate("() => { const o = []; const w = document.createTreeWalker(document, NodeFilter.SHOW_COMMENT); while (w.nextNode()) o.push(w.currentNode.nodeValue); return o.join('|'); }")
    attrs = pg.evaluate("() => [...document.querySelectorAll('*')].flatMap(e => [...e.attributes].map(a => a.value)).join('|')")
    data, pages = pdf_pages(pg); pdftxt = '\n'.join(pages)
    (OUT / 'tilaus_asiakas.pdf').write_bytes(data); pg.screenshot(path=str(OUT / 'tilaus_asiakas.png'), full_page=True)
    check('KONTROLLI: asiakkaan versiossa muut tekstit ovat mukana (testi katsoo oikeaa asiaa)', all(x in html for x in ('Rantasauna 70x145 HH', 'Sauna 4x4 m', 'Höylähirsi')) and all(x in pdftxt for x in ('Rantasauna', 'Sauna 4x4', 'Höylähirsi', 'TILAUSVAHVISTUS')), pdftxt[:300])
    check('asiakas: ei Sisäinen huomio -otsikkoa tulosteessa', 'Sisäinen huomio' not in T(pg, '#root') and pg.query_selector('.internal-box') is None)
    for lbl, hay in (('DOM (pg.content)', html), ('outerHTML', full), ('kommentit', comments), ('attribuutit', attrs), ('PDF-teksti', pdftxt), ('konsoli', '\n'.join(pg.cons))):
        check(f'asiakas: sisäinen huomio ei näy: {lbl}', 'SALAINEN' not in hay and 'ÄLÄ KERRO' not in hay and 'laskutus vasta tammikuussa' not in hay)
    check('asiakas: ei JS-virheitä', not errs, errs)
    pg._ctx.close()

    # ---------- ASIAKKAAN VERSIO, MÄÄRÄT PIILOSSA (&qty=0) ----------
    pg = page(base + '&doc=tilaus&qty=0', Q()); errs = pg.errs
    rows_txt = pg.evaluate("() => [...document.querySelectorAll('.product-table > tbody > tr:not(.summary-row):not(.section-hdr)')].map(r => r.innerText)")
    check('qty=0: tuoterivit ilman hintoja ja määriä', len(rows_txt) == 4 and not any('€' in r or '415' in r for r in rows_txt) and all(not re.search(r'\d', r.replace('95x195', '').replace('M12', '')) for r in rows_txt), rows_txt)
    check('qty=0: otsakkeessa ei Määrä/Yksikkö/Toimitettu/hintasarakkeita', not any(x in T(pg, 'thead') for x in ('Määrä', 'Yksikkö', 'Toimitettu', 'Alv 0%', 'Rivihinta')), T(pg, 'thead'))
    check('qty=0: colspan kattaa sarakkeet', pg.evaluate("() => document.querySelector('.section-hdr td').colSpan === document.querySelectorAll('thead th').length"))
    check('qty=0: loppusummat samat kuin määrien kanssa', totals(pg) == n_cust, (totals(pg), n_cust))
    check('qty=0: sovitut asiat ja johdanto ennallaan', T(pg, '.agreed-title') == 'SOVITTU ASIAKKAAN KANSSA' and 'Kiitämme tilauksestanne' in T(pg, '.intro-text'))
    hq = pg.content() + pg.evaluate("() => document.documentElement.outerHTML")
    check('qty=0: sisäinen huomio ei näy', 'SALAINEN' not in hq and 'laskutus vasta tammikuussa' not in hq and pg.query_selector('.internal-box') is None)
    data, _ = pdf_pages(pg); (OUT / 'tilaus_asiakas_ilman_maaria.pdf').write_bytes(data); pg.screenshot(path=str(OUT / 'tilaus_asiakas_ilman_maaria.png'), full_page=True)
    check('qty=0: ei JS-virheitä', not errs, errs); pg._ctx.close()

    # ---------- OMA KAPPALE ----------
    pg = page(base + '&doc=tilaus&oma=1', Q()); errs = pg.errs
    check('oma: otsikko + pieni "Oma kappale, ei asiakkaalle"', T(pg, '.doc-title').replace('\n', '|') in ('TILAUSVAHVISTUS|Oma kappale, ei asiakkaalle', 'TILAUSVAHVISTUS||Oma kappale, ei asiakkaalle') and T(pg, '.doc-title .sub') == 'Oma kappale, ei asiakkaalle', T(pg, '.doc-title'))
    check('oma: document.title', pg.title() == 'Tilausvahvistus (oma) — Okkosen Puutuote', pg.title())
    meta = T(pg, '.doc-meta')
    check('oma: Tilausnumero, toimitusviikko, Tilaus vahvistettu; ei antopäivää', 'Tilausnumero' in meta and 'Toimitusviikko' in meta and '10.12.2026' in meta and 'Tarjous' not in meta.replace('Tilausnumero', ''), meta)
    check('oma: ei johdantoa, ei päätöstekstiä, ei footer_textiä', pg.query_selector('.intro-text') is None and pg.query_selector('.closing-text') is None and pg.query_selector('.footer-text') is None and 'Tarjous EI sisällä' not in T(pg, '#root'))
    check('oma: asiakkaan puhelin näkyy', '040-1112223' in T(pg, '.customer-block'), T(pg, '.customer-block'))
    ib = T(pg, '.internal-box')
    check('oma: Sisäinen huomio erillisessä laatikossa, rivinvaihto säilyy', ib is not None and ib.startswith('Sisäinen huomio'.upper()) or (ib or '').lower().startswith('sisäinen huomio'), ib)
    check('oma: sisäisen huomion molemmat rivit ja rivinvaihto', pg.evaluate("() => { const e = document.querySelector('.internal-box .txt'); return e.textContent.includes('\\n') && getComputedStyle(e).whiteSpace === 'pre-wrap' && e.textContent.includes('Toinen rivi'); }"))
    check('oma: sovittu-laatikko, normaalirivit tyhjällä ruudulla ☐, ✕-rivit ilman ruutua',
          T(pg, '.agreed-title') == 'SOVITTU ASIAKKAAN KANSSA' and pg.evaluate("() => [...document.querySelectorAll('.agreed-row:not(.out)')].every(r => r.querySelector('.mk .chk') && r.querySelector('.chk').textContent === '') && document.querySelectorAll('.agreed-row:not(.out) .chk').length === 3 && [...document.querySelectorAll('.agreed-row.out')].every(r => !r.querySelector('.chk') && r.querySelector('.mk').innerText === '✕')"))
    check('oma: ruutu on CSS-laatikko (reunus, kokoa)', pg.evaluate("() => { const c = document.querySelector('.agreed-row .chk'), s = getComputedStyle(c); return parseFloat(s.borderTopWidth) >= 1 && c.getBoundingClientRect().width > 8; }"))
    th = T(pg, 'thead')
    check('oma: sarakkeet Määrä, Yksikkö, Toimitettu; ei hintoja', all(x in th for x in ('Määrä', 'Yksikkö', 'Toimitettu')) and 'Alv 0%' not in th and 'Rivihinta' not in th, th)
    check('oma: jokaisella tuoterivillä määrä + yksikkö + tyhjä Toimitettu-ruutu, ei hintoja',
          pg.evaluate("() => { const rs = [...document.querySelectorAll('.product-table > tbody > tr:not(.summary-row):not(.section-hdr)')]; return rs.length === 4 && rs.every(r => r.querySelector('td:last-child .chk') && !r.innerText.includes('€')); }")
          and '415' in T(pg, '.product-table tbody') and 'jm' in T(pg, '.product-table tbody'))
    check('oma: osio-otsikon colspan kattaa kaikki sarakkeet', pg.evaluate("() => document.querySelector('.section-hdr td').colSpan === document.querySelectorAll('thead th').length"))
    check('oma: loppusummat samat kuin asiakkaan versiossa', totals(pg) == n_cust, (totals(pg), n_cust))
    check('oma: alatunnisteessa Tilausnumero', 'Tilausnumero 2026-199' in T(pg, '.doc-footer'))
    check('oma: ei allekirjoitusriviä, ei Malli-nimeä', 'Allekirjoitus' not in T(pg, '#root') and 'Malli:' not in T(pg, '#root'))
    data, _ = pdf_pages(pg); (OUT / 'tilaus_oma.pdf').write_bytes(data); pg.screenshot(path=str(OUT / 'tilaus_oma.png'), full_page=True)
    check('oma: ei JS-virheitä', not errs, errs); pg._ctx.close()

    # ---------- LOPPUSUMMAT, ALENNUKSET ----------
    for lbl, kw in (('perus', {}), ('alennukset', dict(discount_percent=5, discount_amount=-12.34)), ('lisäalennus %', dict(extra_discount_percent=5, extra_discount_display='percent')),
                    ('lisäalennus €', dict(extra_discount_percent=3, extra_discount_display='amount')), ('lisäalennus piilossa', dict(extra_discount_percent=3))):
        ref = page(base + '&prices=1&tpl=0', Q(**kw)); tr = totals(ref); ref._ctx.close()
        for mode, par in (('asiakas', '&doc=tilaus'), ('oma', '&doc=tilaus&oma=1')):
            pg = page(base + par, Q(**kw)); check(f'loppusummat ({lbl}, {mode}) = tavallisen tarjouksen summat', totals(pg) == tr and 'YHT' in tr[0] + tr[1], (totals(pg), tr)); pg._ctx.close()
    pg = page(base + '&doc=tilaus', Q(extra_discount_percent=5, extra_discount_display='percent'))
    check('lisäalennus näkyy vahvistuksessa kun valittu näkyväksi', 'Lisäalennus' in T(pg, '.summary-box') and 'Alkuperäinen hinta' in T(pg, '.summary-top')); pg._ctx.close()

    # ---------- PARAMETRIT ----------
    for oma in ('', '&oma=1'):
        a = page(base + '&doc=tilaus' + oma, Q()); ha = ROOTHTML(a); a._ctx.close()
        c = page(base + '&doc=tilaus&prices=1&qty=1&tpl=1' + oma, Q(source_template_name='Harjusauna', print_template_name=True)); hc = ROOTHTML(c); c._ctx.close()
        check(f'doc=tilaus{oma}: prices/qty/tpl eivät vaikuta', ha == hc, '')
    a = page(base + '&doc=tilaus&oma=1', Q()); b_ = page(base + '&doc=tilaus&oma=1&qty=0', Q())
    check('oma: qty=0 ei piilota määriä omasta kappaleesta', ROOTHTML(a) == ROOTHTML(b_) and 'Määrä' in T(b_, 'thead')); a._ctx.close(); b_._ctx.close()
    a = page(base + '&oma=1', Q()); b_ = page(base, Q()); check('oma=1 ilman doc=tilaus ei vaikuta', ROOTHTML(a) == ROOTHTML(b_)); a._ctx.close(); b_._ctx.close()
    a = page(base + '&prices=1&tpl=0', Q()); b_ = page(base + '&prices=1&tpl=0&sovitut=0', Q())
    check('tarjous ilman sovitut=1: ei laatikkoa eikä sisäistä huomiota (tilattu, rivit annettu)', a.query_selector('.agreed-box') is None and 'SALAINEN' not in a.content() and ROOTHTML(a) == ROOTHTML(b_)); a._ctx.close(); b_._ctx.close()

    # ---------- NULL-PÄIVÄ, EI TOIMITUSVIIKKOA ----------
    pg = page(base + '&doc=tilaus', Q(order_confirmed_on=None, delivery_week=None)); meta = T(pg, '.doc-meta')
    check('null-päivä: "Tilaus vahvistettu" -riviä ei ole; ei toimitusviikkoakaan', 'Tilaus vahvistettu' not in meta and 'Toimitusviikko' not in meta and 'Tilausnumero' in meta and not pg.errs, meta)
    pg._ctx.close()
    pg = page(base + '&doc=tilaus&oma=1', Q(order_confirmed_on=None, internal_note=None, customer_id=None))
    check('oma: ei sisäistä huomiota -laatikkoa kun huomio on tyhjä; ei asiakasta', pg.query_selector('.internal-box') is None and 'Tilaus vahvistettu' not in T(pg, '.doc-meta') and not pg.errs); pg._ctx.close()
    pg = page(base + '&doc=tilaus&oma=1', Q(internal_note='   \n  ')); check('oma: pelkkää tyhjää sisältävä huomio ei tee laatikkoa', pg.query_selector('.internal-box') is None); pg._ctx.close()

    # ---------- TARJOUS + sovitut=1 ----------
    pg = page(base + '&prices=1&tpl=0&sovitut=1', Q(status='QUOTED')); errs = pg.errs
    check('tarjous sovitut=1: laatikon otsikko TARJOUKSEN SISÄLTÖ', T(pg, '.agreed-title') == 'TARJOUKSEN SISÄLTÖ', T(pg, '.agreed-title'))
    check('tarjous sovitut=1: pallukat ja ✕-rivit, ei valintaruutuja', ALL(pg, '.agreed-row:not(.out) .mk') == ['•', '•', '•'] and ALL(pg, '.agreed-row.out .mk') == ['✕', '✕'] and pg.query_selector('.chk') is None)
    check('tarjous sovitut=1: laatikko johdannon jälkeen ja taulukon edellä', pg.evaluate("() => { const i = document.querySelector('.intro-text'), a = document.querySelector('.agreed-box'), t = document.querySelector('.product-table'); return !!(i.compareDocumentPosition(a) & 4) && !!(a.compareDocumentPosition(t) & 4); }"))
    check('tarjous sovitut=1: otsikko ja hinnat ennallaan, sisäinen huomio ei mukana', T(pg, '.doc-title') == 'TARJOUS' and 'Tarjous voimassa' in T(pg, '.doc-meta') and '€' in T(pg, '.product-table tbody') and 'SALAINEN' not in pg.content() and not errs)
    pg.screenshot(path=str(OUT / 'tarjous_sovitut.png'), full_page=True); data, _ = pdf_pages(pg); (OUT / 'tarjous_sovitut.pdf').write_bytes(data)
    pg._ctx.close()
    pg = page(base + '&prices=1&tpl=0&sovitut=1', Q(status='QUOTED', agreed_items=[{'h': 'Tyhjä', 'out': False, 'rows': ['']}]))
    check('sovitut=1 mutta ei rivejä: koko laatikko jää pois', pg.query_selector('.agreed-box') is None); pg._ctx.close()
    pg = page(base + '&prices=1&tpl=0&sovitut=1', Q(status='QUOTED', agreed_items=None)); check('sovitut=1, agreed_items null: ei laatikkoa eikä virheitä', pg.query_selector('.agreed-box') is None and not pg.errs); pg._ctx.close()

    # ---------- VIALLINEN DATA ----------
    BAD = ['merkkijono', {'rows': ['x']}, 5, None, [1, 2], {'h': 7, 'out': 'kyllä', 'rows': [1, None, 'OK-RIVI', {'a': 1}, ' ']}, {'h': 'Rivit ei taulukko', 'rows': 'abc'}, {'h': 'X', 'rows': None}, {'h': ['a'], 'rows': ['toinen OK']}]
    for par in ('&doc=tilaus', '&doc=tilaus&oma=1', '&prices=1&sovitut=1'):
        pg = page(base + par, Q(agreed_items=BAD))
        check(f'viallinen agreed_items ({par}): vain kelvolliset rivit, ei virheitä', ALL(pg, '.agreed-row .tx') in (['x', 'OK-RIVI', 'toinen OK'], ['OK-RIVI', 'toinen OK']) and not pg.errs and 'abc' not in T(pg, '.agreed-box'), (ALL(pg, '.agreed-row .tx'), pg.errs)); pg._ctx.close()
    for bad in ('merkkijono', {'h': 'a', 'rows': ['b']}, 42, True):
        pg = page(base + '&doc=tilaus', Q(agreed_items=bad)); check(f'agreed_items={bad!r}: ei laatikkoa eikä virheitä', pg.query_selector('.agreed-box') is None and not pg.errs); pg._ctx.close()
    pg = page(base + '&doc=tilaus', Q(agreed_items=[{'h': 'Ryhmä jolla vain tyhjiä', 'rows': ['']}]))
    check('ryhmä pelkillä tyhjillä riveillä ei tulostu, ei koko laatikkoa', pg.query_selector('.agreed-box') is None); pg._ctx.close()

    # ---------- MYYMÄLÄ ----------
    for lbl, kw in (('kuitti', dict(sale_type='myymala', status='COMPLETED')), ('myymälän tilausvahvistus', dict(sale_type='myymala', status='COMPLETED', requires_invoice=True))):
        ref = page(base + '&prices=1&tpl=0', Q(**kw)); hr = ROOTHTML(ref); ref._ctx.close()
        for par in ('&prices=1&tpl=0&doc=tilaus', '&prices=1&tpl=0&doc=tilaus&oma=1', '&prices=1&tpl=0&sovitut=1', '&prices=1&tpl=0&doc=tilaus&sovitut=1'):
            pg = page(base + par, Q(**kw)); check(f'{lbl} + {par.replace("&prices=1&tpl=0", "")}: tuloste identtinen tavalliseen', ROOTHTML(pg) == hr and pg.query_selector('.agreed-box') is None and 'SALAINEN' not in pg.content()); pg._ctx.close()
        pg = page(base + '&prices=0&tpl=0&doc=tilaus', Q(**kw)); ref = page(base + '&prices=0&tpl=0', Q(**kw))
        check(f'{lbl}: prices=0 + doc=tilaus identtinen', ROOTHTML(pg) == ROOTHTML(ref)); pg._ctx.close(); ref._ctx.close()

    # ---------- ESCAPE ----------
    EVIL = ['<b>lihava</b>', 'A & B &amp; C', 'sitaatti " ja \' merkki', '<img src=x onerror=window.__pwn=1>', '"><script>window.__pwn=2</script>']
    secs = [{'id': 1, 'name': EVIL[3] + 'OSIO<b>x</b>', 'active': True, 'rows': [
        row(1, EVIL[0] + ' & <i>x</i>', EVIL[0], EVIL[3] + 'kpl', 10, desc=EVIL[0] + ' "d" ' + EVIL[3])]}]
    secs[0]['rows'][0]['qty'] = '5<b>q</b>'
    cust = dict(CUST, name='<b>Asiakas</b> & "Oy"', address='<img src=x onerror=window.__pwn=3>', billing_address='<img src=x onerror=window.__pwn=3>', city='<u>Kaupunki</u>', billing_city='<u>Kaupunki</u>', phone='<b>040</b>')
    ev_ag = [{'h': '<b>OTSIKKO</b> & "x"', 'out': False, 'rows': [EVIL[0], EVIL[3], '& &amp; "q" <']}, {'h': '<i>EI</i>', 'out': True, 'rows': [EVIL[3] + '<b>e</b>']}]
    def evq(): return Q(sections_json=L(secs), agreed_items=ev_ag, notes=EVIL[0] + EVIL[3], footer_text='foot ' + EVIL[0] + '\n' + EVIL[3] + ' & "', quote_number='<b>2026</b>&"', delivery_week='<b>vko</b>"', internal_note='sis ' + EVIL[0] + EVIL[3] + ' & "', source_template_name='<b>Mallinimi</b>', print_template_name=True, status='ORDERED')
    for lbl, par in (('tilaus', '&doc=tilaus'), ('oma', '&doc=tilaus&oma=1'), ('tarjous+sovitut', '&prices=1&tpl=1&sovitut=1'), ('tarjous', '&prices=1&tpl=1'), ('tarjous ilman hintoja', '&prices=0&tpl=1')):
        pg = page(base + par, evq(), extra={'customers': [cust, CUST2]}); ref = page(base + par, Q(sections_json=L([dict(secs[0], name='OSIO', rows=[row(1, 'x', 5, 'kpl', 10)])]), source_template_name='M', print_template_name=True, status='ORDERED'))
        inj = pg.evaluate("() => ({imgs: document.querySelectorAll('img').length, onerr: document.querySelectorAll('[onerror]').length, scripts: document.querySelectorAll('#root script').length, pwn: window.__pwn === undefined, b: document.querySelectorAll('#root b').length, i: document.querySelectorAll('#root i, #root u').length})")
        inj0 = ref.evaluate("() => ({b: document.querySelectorAll('#root b').length, imgs: document.querySelectorAll('img').length})")
        check(f'escape ({lbl}): ei injektoituja elementtejä eikä koodin suoritusta', inj['imgs'] == inj0['imgs'] == 1 and inj['onerr'] == 0 and inj['scripts'] == 0 and inj['pwn'] and inj['b'] == inj0['b'] and inj['i'] == 0 and not pg.errs, (inj, inj0, pg.errs))
        txt = T(pg, '#root')
        need = ['<b>lihava</b>', 'OSIO<b>x</b>', 'Asiakas', '<img src=x onerror=window.__pwn=3>', '<u>Kaupunki</u>', '<b>2026</b>&"'] + (['foot <b>lihava</b>'] if lbl != 'oma' else [])
        miss = [x for x in need if x not in txt]
        check(f'escape ({lbl}): merkit näkyvät tekstinä sellaisenaan', not miss, miss)
        if 'sovitut' in lbl or lbl in ('tilaus', 'oma'):
            check(f'escape ({lbl}): sovittujen asioiden tekstit tekstinä', all(x in T(pg, '.agreed-box') for x in ('<b>OTSIKKO</b> & "x"', '<b>lihava</b>', '& &amp; "q" <', '<i>EI</i>')), T(pg, '.agreed-box'))
        if lbl == 'oma': check('escape (oma): sisäinen huomio tekstinä, puhelin tekstinä', 'sis <b>lihava</b>' in T(pg, '.internal-box') and '<b>040</b>' in T(pg, '.customer-block'), T(pg, '.internal-box'))
        pg._ctx.close(); ref._ctx.close()
    # Normaali teksti ei muutu: & ja " säilyvät
    pg = page(base + '&prices=1&tpl=0', quote()); check('tavallinen teksti ei muutu escapessa (& ja koko footer)', 'sähkötyöt & LVI' in T(pg, '.footer-text') and 'ponttaus' in T(pg, '.product-table tbody') and '&amp;' not in T(pg, '#root')); pg._ctx.close()

    # ---------- TARVIKELISTA ----------
    pg = page('print_supply.html?id=q1', Q(sections_json=L(secs), notes=EVIL[3] + '<b>n</b>', quote_number='<b>1</b>'), extra={'customers': [cust, CUST2]})
    check('tarvikelista: otsikko vain TARVIKELISTA', T(pg, '.doc-title') == 'TARVIKELISTA' and 'TILAUSVAHVISTUS' not in T(pg, '#root'), T(pg, '.doc-title'))
    check('tarvikelista: käyttäjän tekstit escapattu', pg.evaluate("() => document.querySelectorAll('img').length") == 1 and pg.evaluate("() => window.__pwn === undefined && document.querySelectorAll('#root b, #root i, #root u').length") == 0 and '<b>lihava</b>' in T(pg, '#root') and not pg.errs, pg.errs)
    pg._ctx.close()

    # ---------- PITKÄ LISTA, SIVUNVAIHDOT ----------
    groups = [{'h': f'Ryhmä {g:02d} otsikko', 'out': g % 5 == 0, 'rows': [f'Ryhmä {g:02d} rivi {r}: ' + ('pitkä selostus tästä sovitusta asiasta joka kuluttaa tilaa ja jatkuu useammalle riville tulosteessa ' * (1 + (g + r) % 3)).strip() for r in range(1, 4 + g % 3)]} for g in range(1, 31)]
    for lbl, par in (('asiakas', '&doc=tilaus'), ('oma', '&doc=tilaus&oma=1'), ('tarjous', '&prices=1&sovitut=1')):
        pg = page(base + par, Q(agreed_items=groups, sections_json=L(MANY)), vp=(1000, 1200)); data, pages = pdf_pages(pg)
        pn = [norm(x) for x in pages]
        check(f'pitkä lista ({lbl}): useita sivuja', len(pages) >= 4, len(pages))
        bad = []
        for g in groups:
            for r in g['rows']:
                if not any(norm(r) in pp for pp in pn): bad.append(r[:40])
        check(f'pitkä lista ({lbl}): yksikään sovittu rivi ei katkea sivunvaihdossa', not bad, bad[:5])
        bad = []
        for g in groups:
            pr = [i for i, pp in enumerate(pn) if g['h'] in pp]; r0 = norm(g['rows'][0])
            if not pr or not any(r0 in pn[i] for i in pr): bad.append(g['h'])
        check(f'pitkä lista ({lbl}): ryhmän otsikko ei jää yksin sivun loppuun', not bad, bad[:5])
        sp = pg.evaluate("() => document.querySelectorAll('.agreed-row').length")
        check(f'pitkä lista ({lbl}): kaikki rivit tulostuvat', sp == sum(len(g['rows']) for g in groups) and not pg.errs, sp)
        if lbl == 'asiakas': (OUT / 'tilaus_pitka.pdf').write_bytes(data); pg.screenshot(path=str(OUT / 'tilaus_pitka.png'), full_page=True)
        if lbl == 'oma': (OUT / 'tilaus_oma_pitka.pdf').write_bytes(data)
        pg._ctx.close()
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
