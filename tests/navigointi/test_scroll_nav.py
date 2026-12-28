# Kelluvien siirtymänappien testit (12.12.2026). Playwright + tyhjä mock-Supabase, ei koske oikeaan kantaan.
# Ajo repon juuresta:  python3 tests/navigointi/test_scroll_nav.py
# Negatiivinen kontrolli: SCROLLNAV_ROOT=/polku/vanhaan/orders python3 tests/navigointi/test_scroll_nav.py  (pitää kaatua)
import os, sys, pathlib
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('SCROLLNAV_ROOT') or HERE.parents[1] / 'orders')
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock-supabase.js').read_text(encoding='utf-8')

# sivu: tila. "both" = ↑↓ näkyvät kun sivu on ruutua pidempi; "top" = vain ↑ kun on vieritetty alas.
PAGES = {
    'tarjous': 'both', 'tarjoukset': 'both', 'hinnasto': 'both', 'myymala': 'both',
    'laskutus': 'both', 'varasto': 'both', 'kalenteri': 'top', 'todo': 'top',
}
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

NAV = '#scrollNav'
visible = lambda pg: pg.evaluate("() => { const n = document.getElementById('scrollNav'); return !!n && getComputedStyle(n).display !== 'none' && !n.hidden; }")
n_buttons = lambda pg: pg.evaluate("() => { const n = document.getElementById('scrollNav'); return n ? n.querySelectorAll('button').length : 0; }")
scroll_y = lambda pg: pg.evaluate('() => Math.round(window.scrollY)')
max_y = lambda pg: pg.evaluate('() => document.documentElement.scrollHeight - window.innerHeight')

# Pakotetaan lyhyt sivu: piilotetaan kaikki muu kuin napit. Pitkä sivu: lisätään 4000 px korkea lohko (= paljon rivejä).
SHORT_ON = "() => { const s = document.createElement('style'); s.id = '__short'; s.textContent = 'body > *:not(#scrollNav):not(script){display:none !important}'; document.head.appendChild(s); }"
SHORT_OFF = "() => document.getElementById('__short')?.remove()"
TALL = "() => { const d = document.createElement('div'); d.id = '__tall'; d.style.height = '4000px'; document.body.insertBefore(d, document.getElementById('scrollNav')); }"

def wait_scroll(pg, target, ms=2500):
    for _ in range(ms // 100):
        pg.wait_for_timeout(100)
        if abs(scroll_y(pg) - target) <= 3: return True
    return False

with sync_playwright() as p:
    b = p.chromium.launch()
    for vw, vh, tag in [(1280, 900, 'työpöytä'), (390, 844, 'mobiili')]:
        ctx = b.new_context(viewport={'width': vw, 'height': vh})
        for page, mode in PAGES.items():
            T = f'{page} ({tag})'
            pg = ctx.new_page(); pg.route('**/*', route); pg.on('dialog', lambda d: d.dismiss())
            pg.goto(f'http://t.local/orders/{page}.html'); pg.wait_for_timeout(700)
            check(f'{T}: napit ovat sivulla', pg.query_selector(NAV) is not None)
            check(f'{T}: nappeja {2 if mode == "both" else 1}', n_buttons(pg) == (2 if mode == 'both' else 1), n_buttons(pg))

            # Lyhyt sivu → ei nappeja
            pg.evaluate(SHORT_ON); pg.evaluate('() => window.scrollTo(0, 0)'); pg.wait_for_timeout(200)
            check(f'{T}: lyhyt sivu → napit piilossa', not visible(pg))
            pg.evaluate(SHORT_OFF)

            # Pitkä sivu (paljon rivejä)
            pg.evaluate(TALL); pg.evaluate('() => window.scrollTo(0, 0)'); pg.wait_for_timeout(300)
            if mode == 'both':
                check(f'{T}: pitkä sivu → napit näkyvät heti', visible(pg))
                box = pg.query_selector(NAV).bounding_box() if pg.query_selector(NAV) else None
                check(f'{T}: napit oikeassa alakulmassa näkyvissä', box and box['x'] + box['width'] <= vw and box['y'] + box['height'] <= vh and box['x'] > vw - 120 and box['y'] > vh - 160, box)
                if visible(pg):
                    pg.screenshot(path=str(OUT / f'{page}_{tag}.png'))
                    pg.click(f'{NAV} button[title="Siirry loppuun"]')
                    check(f'{T}: ↓ vie loppuun', wait_scroll(pg, max_y(pg)), (scroll_y(pg), max_y(pg)))
                    check(f'{T}: napit näkyvät myös lopussa', visible(pg))
                    pg.click(f'{NAV} button[title="Takaisin alkuun"]')
                    check(f'{T}: ↑ vie alkuun', wait_scroll(pg, 0), scroll_y(pg))
                else:
                    for n in ('↓ vie loppuun', 'napit näkyvät myös lopussa', '↑ vie alkuun'): check(f'{T}: {n}', False, 'napit eivät näy')
            else:
                check(f'{T}: sivun yläosassa ↑ piilossa', not visible(pg))
                pg.evaluate('() => window.scrollTo(0, 300)'); pg.wait_for_timeout(200)
                check(f'{T}: vähän vieritetty → ↑ yhä piilossa', not visible(pg))
                pg.evaluate('() => window.scrollTo(0, 2500)'); pg.wait_for_timeout(200)
                check(f'{T}: paljon vieritetty → ↑ näkyy', visible(pg))
                if visible(pg):
                    pg.screenshot(path=str(OUT / f'{page}_{tag}.png'))
                    pg.click(f'{NAV} button[title="Takaisin alkuun"]')
                    check(f'{T}: ↑ vie alkuun', wait_scroll(pg, 0), scroll_y(pg))
                    pg.wait_for_timeout(150)
                    check(f'{T}: alussa ↑ piiloutuu taas', not visible(pg))
                else:
                    for n in ('↑ vie alkuun', 'alussa ↑ piiloutuu taas'): check(f'{T}: {n}', False, 'nappi ei näy')

            # Sivun viimeinen rivi ei jää lopussa nappien alle (koko levyinen merkkirivi sivun loppuun)
            pg.evaluate("() => { const m = document.createElement('div'); m.id = '__last'; m.style.cssText = 'height:30px;width:100%'; document.body.insertBefore(m, document.getElementById('scrollNav')); }")
            pg.wait_for_timeout(100); pg.evaluate('() => window.scrollTo(0, 1e7)'); pg.wait_for_timeout(250)
            ov = pg.evaluate("() => { const n = document.getElementById('scrollNav'); if (!n) return [1, 0]; const a = document.getElementById('__last').getBoundingClientRect(), r = n.getBoundingClientRect(); return [Math.round(a.bottom), Math.round(r.top)]; }")
            check(f'{T}: lopussa viimeinen rivi nappien yläpuolella', visible(pg) and ov[0] <= ov[1], ov)
            pg.evaluate(SHORT_ON); pg.evaluate('() => window.scrollTo(0, 0)'); pg.wait_for_timeout(200)
            check(f'{T}: lyhyellä sivulla ei ylimääräistä tilaa', pg.evaluate('() => getComputedStyle(document.body).paddingBottom') == '0px', pg.evaluate('() => getComputedStyle(document.body).paddingBottom'))
            pg.evaluate(SHORT_OFF)

            # Tuloste: napit eivät näy paperilla
            pg.evaluate('() => window.scrollTo(0, 2500)'); pg.wait_for_timeout(150)
            pg.emulate_media(media='print')
            check(f'{T}: tulosteessa napit piilossa', not visible(pg))
            check(f'{T}: tulosteessa ei ylimääräistä alatilaa', pg.evaluate('() => getComputedStyle(document.body).paddingBottom') == '0px')
            pg.emulate_media(media='screen')
            pg.close()
        ctx.close()

    # Sisältö latautuu myöhemmin (esim. hinnasto hakee rivit): napit tulevat näkyviin ilman vieritystä
    ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    pg = ctx.new_page(); pg.route('**/*', route)
    pg.goto('http://t.local/orders/hinnasto.html'); pg.wait_for_timeout(700)
    pg.evaluate(SHORT_ON); pg.wait_for_timeout(200)
    before = visible(pg)
    pg.evaluate("() => { const s = document.getElementById('__short'); s.textContent = 'body > *:not(#scrollNav):not(script):not(#__late){display:none !important}'; const d = document.createElement('div'); d.id='__late'; d.style.height='3000px'; document.body.appendChild(d); }")
    pg.wait_for_timeout(300)
    check('hinnasto: myöhemmin latautuvat rivit → napit ilmestyvät', not before and visible(pg), (before, visible(pg)))
    ctx.close(); b.close()

ok = sum(1 for _, c in results if c)
print(f'\n{ok}/{len(results)} OK')
sys.exit(0 if ok == len(results) else 1)
