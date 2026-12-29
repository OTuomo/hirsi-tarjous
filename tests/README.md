# Testit

Selaintestit ajetaan mock-Supabasea vasten: **oikeaan kantaan ei kirjoiteta mitään.**
Supabase-kirjasto (CDN) ja `auth-guard.js` korvataan testissä, sivu ladataan suoraan `orders/`-kansiosta.

| Kansio | Sivu | Tarkistuksia | Tehty |
|--------|------|--------------|-------|
| `hinnasto/` | `orders/hinnasto.html` — Varasto-osio, alaraja vs saldo, toimittajan nro + EAN, mobiili, tapahtumapäivä, tyhjä hinta (varastotuote 0 €, aktiivinen vaatii hinnan, CSV, virheet suomeksi), varastopaikan nimen korjaus, aakkosjärjestys oletuksena, yksikkö säilyy muokattaessa | 112 | 10.12.2026 (Vaihe 27), päivä + hinta 11.12., paikan nimi 17.12., järjestys 23.12., yksikkö 29.12. |
| `varasto/` | `orders/varasto.html` — kirjausten tapahtumapäivä (kappale-, pituus- ja nipputavara, inventaarion laskentapäivä, historia, virheviestit), linkitetyn nimikkeen nimi lukittu (v6), varastopaikan nimen korjaus, uuden nimikkeen kate-% + myyntihinnan esikatselu | 70 | 11.12.2026, paikan nimi 17.12., kate 23.12. |
| `kanta/` | Kanta-SQL PGlitellä: `schema_v4.sql` (rakenne 11.12., ei dataa) + `varasto_migraatio_v5.sql` + peruutus — tapahtumapäivä, arvo päivälle, lukitus, avaus, oikeudet | 69 | 11.12.2026 |
| `kanta/` (v6) | `test_v6.mjs`: rakenne + v5 + `schema_v5_kytkenta.sql` (hinnasto↔varasto-triggerit ja -funktiot oikeasta kannasta 11.12.) + `varasto_migraatio_v6.sql` + peruutus — nimi hinnastosta, tuplanimi koodilla, tuplasuoja, kertakorjaus | 36 | 11.12.2026 |
| `kanta/` (v7) | `test_v7.mjs`: `varasto_migraatio_v7.sql` + peruutus — `stock_create_item(p_kate_percent)`: kate ja myyntihinta hinnastoon, vanha kutsu ennallaan, nippu, virheelliset arvot, oikeudet | 21 | 23.12.2026 |
| `kanta/` (v8) | `test_v8.mjs`: `varasto_migraatio_v8.sql` + peruutus — hinnastoon linkitetyn nipun arvo metreistä (€/jm, €/m), kpl- ja kuutiohinta ennallaan, muu yksikkö varoittaa, muut rivit täsmälleen samat, lukitus, turvatarkistukset. Negatiivinen kontrolli: `node test_v8.mjs --ilman-v8`. **Migraatiota ei ole vielä ajettu oikeaan kantaan** (ajetaan inventaarion lukituksen jälkeen) | 29 | 29.12.2026 |
| `varastoarvo/` | `orders/print_varastoarvo.html` — arvo päivälle, lukitus, uudelleenlukitus, avaus, lukittu raportti, CSV + Excel (openpyxl), virheet, mobiili, tarkistuslista ennen lukitusta. Kiinteä data `value_lines_fixture.json` tuotetaan kanta-SQL:stä (`node test_v5.mjs --write-fixture`) | 84 | 11.12.2026, tarkistuslista 29.12. |
| `hinnasto/` (opastus) | `test_opastus.py`: poisto → piilotus (käytön tarkistus varastosta, kokoonpanoista ja tarjouksista), kate puuttuu -kysymys ja -vihje, toimittajan numero väärässä kentässä, "Kate puuttuu" -välilehti, pysyvät virheilmoitukset suomeksi, käsin annettu hinta ei katoa avattaessa, mobiili | 94 | 29.12.2026 |
| `varasto/` (opastus) | `test_opastus.py`: nimikkeen poisto + piilotus hinnastosta, "Onko se jokin näistä?" (`similarEntries`), kate puuttuu, määrän yksikkö ja arvo, rullat metreiksi, paikan vahvistus kerran päivässä, "Ei vielä laskettu" -lista, mobiili | 95 | 29.12.2026 |
| `opastus/` | `test_myymala_hinta.py` 46 (hinta puuttuu haussa, rivillä ja ennen tulostusta), `test_kopiointi.py` 38 (tarjoukset + asiakkaat: kolme nappia, Peruuta ei kopioi), `test_virheet.py` 81 (kalenteri, todo, laskutus, tarjoukset, metsälogit: virheet suomeksi) | 165 | 29.12.2026 |
| `opastus/` (puhelin, hiljaiset virheet) | `test_puhelin.py` 26 (tarjous + myymala 390 px: tuotteen valinta kortilta, kohde oikeaan kenttään, sivu ei leveämpi kuin ruutu; työpöytä ennallaan), `test_hiljaiset_virheet.py` 37 (todo, laskutus, metsälogit, tarjouslista: epäonnistunut tallennus, poisto tai lataus ei näytä onnistuneelta) | 63 | 29.12.2026 |
| `navigointi/` | Kelluvat siirtymänapit: tarjous, tarjoukset, hinnasto, myymala, laskutus, varasto (↑↓ kun sivu on ruutua pidempi), kalenteri, todo (vain ↑ vierityksen jälkeen) — piilotus lyhyellä sivulla, vieritys, myöhemmin latautuvat rivit, viimeinen rivi ei jää nappien alle, tuloste. Työpöytä + 390 px mobiili. Yleinen tyhjä mock (`mock-supabase.js`). Negatiivinen kontrolli: `SCROLLNAV_ROOT=<vanha orders-kansio>` | 193 | 12.12.2026 |
| `tulosteet/` | `test_vertailu.py`: nykyiset tulosteet (tarjous, kuitti, myymälän tilausvahvistus, tarvikelista) vertailussa golden-tiedostoihin — eivät saa muuttua vahingossa (ei `--write-golden` ilman tarkoitusta) | 54 | 17.12.2026 |
| `tulosteet/` (tilausvahvistus) | `test_tilausvahvistus.py`: `print_quote.html?doc=tilaus` (asiakas + oma kappale), tarjouksen `&sovitut=1`, sovittujen asioiden laatikko, sisäinen huomio ei asiakkaan versioon, loppusummat, myymälä ennallaan, escape, tarvikelistan otsikko, pitkä lista (PDF-sivut, rivit eivät katkea), määrät asiakkaan versiossa ja `qty=0`. Kuvat/PDF `tulosteet/out/` | 123 | 17.12.2026, määrät 18.12. |
| `tulosteet/` (sivunvaihto) | `test_sivunvaihto.py`: uusissa tulosteissa loppusumma on aina viimeisellä sivulla (1–50 riviä), teksti mustaa. Vaatii `pdftotext` | 5 | 17.12.2026 |
| `tarjous/` | `test_sovitut_asiat.py`: `orders/tarjous.html` — Sovitut asiat -modaali (muokkaus, Enter, liitto, siirrot, poistot, sulkeminen), autosave-payload, vahvistuspäivä + Tilausvahvistus-napit, saveDraft-virheet ja single-flight (1 POST), tulostus- ja kopiointikysymykset (URLit), mallitila, escape, mobiili 390 px, määrärasti (ei tallennu, `&qty=0` vain asiakkaan versioon) | 137 | 17.12.2026, määrät 18.12. |
| `tarjous/` (myymäläostos) | `test_myymalaostos.py`: myymälän ostos tarjouslomakkeella — sovitut asiat ja tilausvahvistus piilossa, tulostuu kuittina ilman kysymystä; tavallinen tarjous kysyy ja tulostaa asiat | 56 | 17.12.2026 |
| `tarjous/` (myymälän tallennus) | `test_myymala_tallennus.py`: `orders/myymala.html` — epäonnistunut tallennus näkyy virheenä (myös tyhjä vastaus), uuden ostoksen luonti single-flight (1 POST), tallennus ennen kuittia ja pakkauslistaa (epäonnistuessa ei avata), mallin tallennusvirhe näkyy (myymala + tarjous) | 28 | 18.12.2026 |
| `kanta/` (tilausvahvistus) | `test_tilausvahvistus.mjs`: `agreed_items` + `order_confirmed_on` -migraatio ja peruutus PGlitellä, triggeri (Tilattu/Valmis, ei mallille/myymälälle) | 28 | 17.12.2026 |
| `kirjautuminen/` | `test_kirjautuminen.py`: oikea supabase-js, verkkokutsut mockattu. Kirjautuminen ja paluuosoite (`?id=` säilyy), `?next=` vain omiin sivuihin, salasanan palautus alusta loppuun, kuskisivu, julkaistavan kansion tarkistus (ei github.io-viittauksia eikä salasanoja, linkit ehjiä, `_redirects`, `_headers`, `404.html`). Ajetaan sekä GitHub- että Cloudflare-tyylisillä osoitteilla | 74 | 26.12.2026 |
| `etusivu/` | `test_etusivu.py`: oikea supabase-js + auth-guard, verkkokutsut mockattu, kello 28.12.2026 (viikko 53). Tilausten järjestys, myöhässä olevat, viikot vuodenvaihteen yli, tehtävät, luvut ja `tarjoukset.html?tila=`, **ei euroja eikä summia haussa**, virheet osioittain, 4 ruutukokoa, nav.js joka sivulla | 50 | 28.12.2026, Valmis-luku 29.12. |
| `varasto/` | `test_nippulomake.py`: Uusi nippu ja Pikasyöttö. Nimikettä ei arvata, tammi–maaliskuussa kysytään, oliko nippu varastossa jo 31.12. (ei, jos päivä on lukittu) | 43 | 29.12.2026 |
| `opastus/` | `test_pikkuviat.py`: myymäläostos aukeaa myymälään eikä muutu avaamisesta, tänään ja eräpäivä paikallisena päivänä (yö, kesäaika), supabase-js sama tarkka versio joka sivulla | 24 | 29.12.2026 |
| `opastus/` (myymälälista) | `test_myymalalista.py`: tarjouslistan Myymälä-välilehti. Kassaan maksetut ostokset pois Valmis-listalta ja -luvusta, laskutettavat molemmissa, haku, sarakkeet, arkistointi, tyhjä lista ja latausvirhe, työpöytä + 390 px | 44 | 29.12.2026 |
| `valikko/` | `test_valikko.py`: yhteinen valikko `nav.js` 11 sivulla (työpöytä + 390 px): sama sisältö, oma sivu korostettu, mikään ei peitä rivejä, sulkeutuu, sama `?v=`-numero joka sivulla, osoite ilman `.html`:ää, roolit (toimisto, `worker`, `driver`, tuntematon), varalinkki kun nav.js ei lataudu, etusivun "Muut sivut" | 128 | 28.12.2026 |

## Ajo

```bash
pip install playwright
python3 -m playwright install chromium
python3 tests/hinnasto/test_hinnasto.py      # repon juuresta
pip install openpyxl                         # varastoarvo-testin Excel-tarkistus
python3 tests/varastoarvo/test_varastoarvo.py
python3 tests/varasto/test_varasto.py
python3 tests/navigointi/test_scroll_nav.py
python3 tests/hinnasto/test_opastus.py && python3 tests/varasto/test_opastus.py
python3 tests/opastus/test_myymala_hinta.py && python3 tests/opastus/test_kopiointi.py && python3 tests/opastus/test_virheet.py
python3 tests/opastus/test_puhelin.py && python3 tests/opastus/test_hiljaiset_virheet.py
python3 tests/opastus/test_myymalalista.py
python3 tests/tulosteet/test_vertailu.py
python3 tests/tulosteet/test_tilausvahvistus.py
python3 tests/tulosteet/test_sivunvaihto.py
python3 tests/tarjous/test_sovitut_asiat.py   # kestää ~2 min (autosave-viiveet)
python3 tests/tarjous/test_myymalaostos.py
python3 tests/tarjous/test_myymala_tallennus.py
npm i --prefix /tmp/sb @supabase/supabase-js@2.121.0 && SUPABASE_JS=/tmp/sb/node_modules/@supabase/supabase-js/dist/umd/supabase.js python3 tests/kirjautuminen/test_kirjautuminen.py
SUPABASE_JS=/tmp/sb/node_modules/@supabase/supabase-js/dist/umd/supabase.js python3 tests/etusivu/test_etusivu.py
SUPABASE_JS=/tmp/sb/node_modules/@supabase/supabase-js/dist/umd/supabase.js python3 tests/valikko/test_valikko.py
cd tests/kanta && npm install && node test_v5.mjs && node test_v6.mjs && node test_v7.mjs && node test_v8.mjs && node test_tilausvahvistus.mjs   # kanta-SQL (Node 18+)
```

Tulostaa `PASS`/`FAIL` jokaisesta tarkistuksesta ja lopuksi `63/63 OK`. Kuvakaappaukset
(työpöytä + 390 px mobiili) menevät kansioon `tests/hinnasto/out/` (ei repossa).

## Uuden testin tekeminen

- `mock-supabase.js` on muistinvarainen kanta: siemendata (`window.__DB`), kirjausloki (`window.__LOG`)
  ja virheiden pakotus (`window.__FAIL = { taulu: true }`, tietty kantavirhe `window.__FAILERR = { taulu: { code, message } }`). Se jäljittelee kannan tärkeimmät säännöt
  (EAN uniikki, `products.price` ei null, saldo ei negatiiviseksi, poistettuun paikkaan ei lisätä, `stock_count`, `stock_item_for_product`).
- Negatiivinen kontrolli (hinnasto, varasto, tulosteet/tilausvahvistus, tarjous): `ORDERS_ROOT=<vanha orders-kansio>` ajaa testit vanhaa koodia vastaan — uusien testien pitää kaatua.
- Testi tarkistaa sekä näkymän että sen, mitä sivu lähettää kantaan (`__LOG`).
- varasto.html:n testit (10.12., 47 tarkistusta) eivät jääneet talteen — tehdään tähän samaan malliin seuraavan varasto-muutoksen yhteydessä.
