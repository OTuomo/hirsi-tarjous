# Testit

Selaintestit ajetaan mock-Supabasea vasten: **oikeaan kantaan ei kirjoiteta mitään.**
Supabase-kirjasto (CDN) ja `auth-guard.js` korvataan testissä, sivu ladataan suoraan `orders/`-kansiosta.

| Kansio | Sivu | Tarkistuksia | Tehty |
|--------|------|--------------|-------|
| `hinnasto/` | `orders/hinnasto.html` — Varasto-osio, alaraja vs saldo, toimittajan nro + EAN, mobiili, tapahtumapäivä, tyhjä hinta (varastotuote 0 €, aktiivinen vaatii hinnan, CSV, virheet suomeksi), varastopaikan nimen korjaus | 97 | 10.12.2026 (Vaihe 27), päivä + hinta 11.12., paikan nimi 17.12. |
| `varasto/` | `orders/varasto.html` — kirjausten tapahtumapäivä (kappale-, pituus- ja nipputavara, inventaarion laskentapäivä, historia, virheviestit), linkitetyn nimikkeen nimi lukittu (v6), varastopaikan nimen korjaus | 51 | 11.12.2026, paikan nimi 17.12. |
| `kanta/` | Kanta-SQL PGlitellä: `schema_v4.sql` (rakenne 11.12., ei dataa) + `varasto_migraatio_v5.sql` + peruutus — tapahtumapäivä, arvo päivälle, lukitus, avaus, oikeudet | 69 | 11.12.2026 |
| `kanta/` (v6) | `test_v6.mjs`: rakenne + v5 + `schema_v5_kytkenta.sql` (hinnasto↔varasto-triggerit ja -funktiot oikeasta kannasta 11.12.) + `varasto_migraatio_v6.sql` + peruutus — nimi hinnastosta, tuplanimi koodilla, tuplasuoja, kertakorjaus | 36 | 11.12.2026 |
| `varastoarvo/` | `orders/print_varastoarvo.html` — arvo päivälle, lukitus, uudelleenlukitus, avaus, lukittu raportti, CSV + Excel (openpyxl), virheet, mobiili. Kiinteä data `value_lines_fixture.json` tuotetaan kanta-SQL:stä (`node test_v5.mjs --write-fixture`) | 68 | 11.12.2026 |
| `navigointi/` | Kelluvat siirtymänapit: tarjous, tarjoukset, hinnasto, myymala, laskutus, varasto (↑↓ kun sivu on ruutua pidempi), kalenteri, todo (vain ↑ vierityksen jälkeen) — piilotus lyhyellä sivulla, vieritys, myöhemmin latautuvat rivit, viimeinen rivi ei jää nappien alle, tuloste. Työpöytä + 390 px mobiili. Yleinen tyhjä mock (`mock-supabase.js`). Negatiivinen kontrolli: `SCROLLNAV_ROOT=<vanha orders-kansio>` | 193 | 12.12.2026 |

## Ajo

```bash
pip install playwright
python3 -m playwright install chromium
python3 tests/hinnasto/test_hinnasto.py      # repon juuresta
pip install openpyxl                         # varastoarvo-testin Excel-tarkistus
python3 tests/varastoarvo/test_varastoarvo.py
python3 tests/varasto/test_varasto.py
python3 tests/navigointi/test_scroll_nav.py
cd tests/kanta && npm install && node test_v5.mjs && node test_v6.mjs   # kanta-SQL (Node 18+)
```

Tulostaa `PASS`/`FAIL` jokaisesta tarkistuksesta ja lopuksi `63/63 OK`. Kuvakaappaukset
(työpöytä + 390 px mobiili) menevät kansioon `tests/hinnasto/out/` (ei repossa).

## Uuden testin tekeminen

- `mock-supabase.js` on muistinvarainen kanta: siemendata (`window.__DB`), kirjausloki (`window.__LOG`)
  ja virheiden pakotus (`window.__FAIL = { taulu: true }`, tietty kantavirhe `window.__FAILERR = { taulu: { code, message } }`). Se jäljittelee kannan tärkeimmät säännöt
  (EAN uniikki, `products.price` ei null, saldo ei negatiiviseksi, poistettuun paikkaan ei lisätä, `stock_count`, `stock_item_for_product`).
- Negatiivinen kontrolli (hinnasto, varasto): `ORDERS_ROOT=<vanha orders-kansio>` ajaa testit vanhaa koodia vastaan — uusien testien pitää kaatua.
- Testi tarkistaa sekä näkymän että sen, mitä sivu lähettää kantaan (`__LOG`).
- varasto.html:n testit (10.12., 47 tarkistusta) eivät jääneet talteen — tehdään tähän samaan malliin seuraavan varasto-muutoksen yhteydessä.
