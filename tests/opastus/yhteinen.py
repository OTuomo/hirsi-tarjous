# Yhteiset apurit opastus-testeille (29.12.2026). Ei oikeaa kantaa: REST-mock tai JS-mock selaimessa.
import os, sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent / 'tulosteet'))
ROOT = pathlib.Path(os.environ.get('ORDERS_ROOT') or HERE.parents[1] / 'orders')
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
VIEWS = (('pc', {'width': 1280, 'height': 900}), ('mob', {'width': 390, 'height': 800}))
res = []
def check(n, c, info=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else '\n    ' + str(info)[:700]))
def run(name, fn):
    try: fn()
    except Exception as e: check(name + ' (poikkeus)', False, repr(e)[:500])
def done():
    print(f'\n{sum(res)}/{len(res)} OK'); sys.exit(0 if res and all(res) else 1)
# window.open talteen + oliko käyttäjän klikkaus yhä voimassa (ponnahdusikkunaesto)
OPEN_SPY = """
window.__opens = [];
window.open = (u, t) => { const o = { url: u, gesture: navigator.userActivation.isActive, closed: false }; window.__opens.push(o);
  const w = { close() { o.closed = true; } }; Object.defineProperty(w, 'location', { value: { set href(v) { o.url = v; } } }); return w; };
"""
def modal_fits(pg):
    return pg.evaluate("""() => { const m = document.querySelector('.modal-overlay.open .modal'); if (!m) return false; const r = m.getBoundingClientRect();
      return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight && m.scrollWidth <= m.clientWidth + 1; }""")
