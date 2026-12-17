# VERTAILUTESTI: nykyiset tulosteet (tarjous, kuitti, myymälän tilausvahvistus, tarvikelista) eivät saa muuttua vahingossa.
# golden/ on tuotettu koodilla 9d4048b (17.12.2026, ennen tilausvahvistusta).  Ajo repon juuresta: python3 tests/tulosteet/test_vertailu.py
# Kun tulosteen ulkoasua muutetaan TARKOITUKSELLA: python3 tests/tulosteet/test_vertailu.py --write-golden  ja tarkista git diff.
import os, sys, pathlib, difflib, re
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from fixtures import *; from mock_rest import Mock
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders'); WRITE = '--write-golden' in sys.argv; G = HERE / 'golden'
L = json.dumps
CASES = {  # nimi: (sivu + parametrit, tarjous)
 'tarjous_perus': ('print_quote.html?id=q1&prices=1&tpl=0', quote()),
 'tarjous_ei_rivihintoja': ('print_quote.html?id=q1&prices=0&tpl=0', quote()),
 'tarjous_ilman_parametreja': ('print_quote.html?id=q1', quote()),
 'tarjous_ei_maaria': ('print_quote.html?id=q1&prices=1&qty=0', quote()),
 'tarjous_tilattu': ('print_quote.html?id=q1&prices=1&tpl=0', quote(status='ORDERED', order_confirmed_on='2026-12-10', agreed_items=[{'h': 'Kuuluu', 'out': False, 'rows': ['AVOIN-ASIA']}])),
 'tarjous_alennukset': ('print_quote.html?id=q1&prices=1&tpl=0', quote(discount_percent=5, discount_amount=-12.34, extra_discount_percent=5, extra_discount_display='percent')),
 'tarjous_lisaalennus_eur': ('print_quote.html?id=q1&prices=0&tpl=0', quote(extra_discount_percent=3, extra_discount_display='amount')),
 'tarjous_lisaalennus_piilossa': ('print_quote.html?id=q1&prices=1&tpl=0', quote(extra_discount_percent=3)),
 'tarjous_malli': ('print_quote.html?id=q1&prices=1&tpl=1', quote(source_template_name='Harjusauna', print_template_name=True)),
 'tarjous_minimi': ('print_quote.html?id=q1&prices=1&tpl=0', quote(customer_id=None, notes=None, footer_text=None, delivery_week=None, valid_until=None, quote_number=None, total_gross=None)),
 'tarjous_asiakas2': ('print_quote.html?id=q1&prices=1&tpl=0', quote(customer_id='c2')),
 'tarjous_pitka': ('print_quote.html?id=q1&prices=1&tpl=0', quote(sections_json=L(MANY))),
 'kuitti': ('print_quote.html?id=q1&prices=1&tpl=0', quote(sale_type='myymala', status='COMPLETED')),
 'kuitti_malli': ('print_quote.html?id=q1&prices=1&tpl=1', quote(sale_type='myymala', status='COMPLETED', source_template_name='X')),
 'myymala_vahvistus': ('print_quote.html?id=q1&prices=1&tpl=0', quote(sale_type='myymala', status='COMPLETED', requires_invoice=True)),
 'myymala_vahvistus_ei_hintoja': ('print_quote.html?id=q1&prices=0&tpl=0', quote(sale_type='myymala', status='COMPLETED', requires_invoice=True)),
 'tarvikelista_rivit': ('print_supply.html?id=q1', quote()),
 'tarvikelista_pakkauslista': ('print_supply.html?id=q1', quote(packing_list_json=L(PACK))),
}
GET = "() => document.title + '\\n' + document.getElementById('root').innerHTML"
norm = lambda s: re.sub(r'[ \t]*\n\s*', '\n', s).strip() + '\n'
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '\n' + str(info)[:1500]))
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, (url, q) in CASES.items():
        ctx = b.new_context(viewport={'width': 1000, 'height': 1200}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/*', Mock(ROOT, {'quotes': [q], 'customers': [CUST, CUST2]}).route)
        pg.goto('http://t.local/orders/' + url); pg.wait_for_selector('.page-wrap', timeout=5000)
        got = norm(pg.evaluate(GET)); pages = len(re.findall(rb'/Type\s*/Page[^s]', pg.pdf(format='A4', print_background=True)))
        got += f'PDF-sivuja: {pages}\n'; f = G / f'{name}.html'
        if WRITE: f.write_text(got, encoding='utf-8')
        exp = f.read_text(encoding='utf-8')
        # Sovittu muutos (suunnitelma luku 4): tarvikelistan otsikosta poistuu sana TILAUSVAHVISTUS
        if name.startswith('tarvikelista'): exp = exp.replace('TILAUSVAHVISTUS<br>TARVIKELISTA', 'TARVIKELISTA'); got = got.replace('TILAUSVAHVISTUS<br>TARVIKELISTA', 'TARVIKELISTA')
        check(f'{name}: tuloste ennallaan', got == exp, '\n'.join(difflib.unified_diff(exp.splitlines(), got.splitlines(), 'golden', 'nyt', lineterm='', n=1)))
        check(f'{name}: ei sisäistä huomiota eikä JS-virheitä', 'SALAINEN' not in pg.content() and not errs, errs)
        if 'PIILOTETTU OVI' in q['sections_json']: check(f'{name}: piilotettu, nolla- ja passiivinen rivi poissa', not any(x in got for x in ('PIILOTETTU', 'NOLLARIVI', 'PASSIIVINEN')))
        if name == 'tarjous_tilattu': check(f'{name}: tarjouksessa ei sovittuja asioita ilman valintaa', 'AVOIN-ASIA' not in pg.content())
        ctx.close()
    b.close()
print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if all(res) else 1)
