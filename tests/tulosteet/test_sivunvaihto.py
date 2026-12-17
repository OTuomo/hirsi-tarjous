# Uusien tulosteiden sivunvaihto: viimeiselle sivulle ei saa jäädä pelkkä alatunniste (löytyi 17.12.2026 kuvista), teksti mustaa.
# Ajo repon juuresta: python3 tests/tulosteet/test_sivunvaihto.py   (vaatii pdftotext = poppler-utils)
import os, sys, pathlib, json, subprocess, tempfile
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from fixtures import *; from mock_rest import Mock
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
AG = [{'h': 'Toimitukseen kuuluu', 'out': False, 'rows': ['Sauna', 'Ovi']}, {'h': 'Ei kuulu', 'out': True, 'rows': ['Sähköt', 'Perustukset']}]
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else f'  ← {info}'))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pdf = pathlib.Path(tempfile.mkdtemp()) / 's.pdf'
    for name, params in (('asiakkaalle', 'doc=tilaus'), ('oma', 'doc=tilaus&oma=1'), ('tarjous + sovitut', 'prices=1&tpl=0&sovitut=1')):
        bad = []
        for n in range(1, 51):
            q = quote(status='ORDERED', order_confirmed_on='2026-12-10', agreed_items=AG, sections_json=json.dumps([{'id': 1, 'name': 'Osio', 'active': True, 'rows': [row(i, f'Tuote {i}', i, 'kpl', 10) for i in range(1, n + 1)]}]))
            pg.unroute_all(); pg.route('**/*', Mock(ROOT, {'quotes': [q], 'customers': [CUST]}).route)
            pg.goto('http://t.local/orders/print_quote.html?id=q1&' + params); pg.wait_for_selector('.page-wrap')
            pdf.write_bytes(pg.pdf(format='A4', print_background=True))
            pages = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True).stdout.split('\f')[:-1]
            if 'YHT:' not in pages[-1] or any(f'Tuote {i}\n' not in ''.join(pages).replace(' ', ' ') and f'Tuote {i} ' not in ''.join(pages) for i in range(1, n + 1)): bad.append(n)
        check(f'{name}: 1–50 tuoteriviä, loppusumma aina viimeisellä sivulla ja kaikki rivit mukana', not bad, bad)
        if 'doc=' in params: check(f'{name}: teksti on mustaa', pg.eval_on_selector('.customer-block .name', 'e => getComputedStyle(e).color') == 'rgb(0, 0, 0)')
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
