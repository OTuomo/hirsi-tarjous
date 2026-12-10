# Testit

Selaintestit ajetaan mock-Supabasea vasten: **oikeaan kantaan ei kirjoiteta mitään.**
Supabase-kirjasto (CDN) ja `auth-guard.js` korvataan testissä, sivu ladataan suoraan `orders/`-kansiosta.

| Kansio | Sivu | Tarkistuksia | Tehty |
|--------|------|--------------|-------|
| `hinnasto/` | `orders/hinnasto.html` — Varasto-osio, alaraja vs saldo, toimittajan nro + EAN, mobiili | 63 | 10.12.2026 (Vaihe 27) |

## Ajo

```bash
pip install playwright
python3 -m playwright install chromium
python3 tests/hinnasto/test_hinnasto.py      # repon juuresta
```

Tulostaa `PASS`/`FAIL` jokaisesta tarkistuksesta ja lopuksi `63/63 OK`. Kuvakaappaukset
(työpöytä + 390 px mobiili) menevät kansioon `tests/hinnasto/out/` (ei repossa).

## Uuden testin tekeminen

- `mock-supabase.js` on muistinvarainen kanta: siemendata (`window.__DB`), kirjausloki (`window.__LOG`)
  ja virheiden pakotus (`window.__FAIL = { taulu: true }`). Se jäljittelee kannan tärkeimmät säännöt
  (EAN uniikki, saldo ei negatiiviseksi, poistettuun paikkaan ei lisätä, `stock_count`, `stock_item_for_product`).
- Testi tarkistaa sekä näkymän että sen, mitä sivu lähettää kantaan (`__LOG`).
- varasto.html:n testit (10.12., 47 tarkistusta) eivät jääneet talteen — tehdään tähän samaan malliin seuraavan varasto-muutoksen yhteydessä.
