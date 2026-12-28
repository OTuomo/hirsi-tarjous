# CLAUDE.md — Okkosen Puutuote Oy tarjousjärjestelmä (julkinen lyhennelmä)

> **Tämä on repon julkinen kopio** (päivitetty 2026-12-11). Ajantasainen ja täydellinen dokumentaatio on Clauden projektissa
> "Okkosen puutuote" (`CLAUDE.md` + `claude/*.md`) — alla mainitut `claude/…`-tiedostot ovat siellä, eivät tässä repossa.
> Repo on julkinen: tähän ei kirjoiteta salasanoja, ylläpidon sisäisiä tietoja eikä oikeaa dataa.

Tämä tiedosto antaa Claudelle kontekstin projektista. Lue tämä aina ensin, sitten `claude/ALOITA_TASTA.md` (missä mennään nyt).
**11.12.2026 alkaen tämä on lyhyt hakemisto** — yksityiskohdat ovat aiheittain `claude/CLAUDE_*.md`-tiedostoissa (taulukko alla).
Lue vain ne osat, joita työ koskee. Alkuperäinen yksi iso tiedosto jaettiin 11.12. ilman että mitään poistettiin (tarkistettu rivi riviltä);
jaon jälkeen osiin lisättiin 10.–11.12. muutokset.

---

## Dokumenttikartta — mitä luetaan milloin

| Dokumentti | Sisältö | Lue kun |
|---|---|---|
| `claude/ALOITA_TASTA.md` | Missä mennään, seuraava työ, Supabase-sääntö, yhteydet | **Aina chatin alussa** |
| `claude/TEKEMATTOMAT_TYOT.md` | Kaikki suunnitellut, aloittamattomat työt + Tuomon päätöksiä odottavat | "Mitä on tekemättä?" |
| `claude/CLAUDE_kanta.md` | Tietokantataulut (customers, products, product_categories, quotes, order_milestones, todos…), hinnoittelukaavat, koodivälit | Kantamuutokset, kyselyt |
| `claude/CLAUDE_varasto.md` | **Varaston nykytila** (stock_*-taulut v2–v6, RPC:t, lukitus, arvo, sivut) + tuotekategoriat | Varasto, hinnaston Varasto-osio, kategoriat |
| `claude/CLAUDE_sivut.md` | Kaikki sivut ja niiden ominaisuudet, valikot, teemat, testit | Mikä tahansa sivumuutos |
| `claude/CLAUDE_tarjous.md` | tarjous.html / myymala.html / print_quote: statukset, myymälä, alennukset, ALV, mallipohjat, lisäalennus, piilotetut rivit, asiakkaan muokkaus, pakkauslista | Tarjous- ja myymälätyö |
| `claude/CLAUDE_kalenteri.md` | Merkkipaalut, kahvihuoneen tuloste, kuukauden tulostus, tehtävät kalenterissa | Kalenteri, merkkipaalut |
| `claude/CLAUDE_suunnitelmat.md` | Suunnitellut mutta aloittamattomat isot kokonaisuudet: ostotilaukset, ohjejärjestelmä | Kun jokin niistä aloitetaan |
| `claude/CLAUDE_muistisaannot.md` | Opitut sudenkuopat ja tekniset muistisäännöt, varmuuskopiot | **Ennen koodausta** (silmäile) |
| `claude/CLAUDE_historia.md` | Korjattujen bugien ja insidenttien tarinat, vanha TODO-lista (17.11.) | Vain tarvittaessa |
| `claude/VARASTO_vaihe25…`, `…vaihe27…`, `…vaihe28…`, `…vaihe29…` | Varastovaiheiden yksityiskohdat, päätökset, testit | Varastotyön taustaksi |
| `claude/TURVALLISUUS_sessio_2026-10-17.md` | Tietoturvasessiot + **pg_dump-ohje** ("Muistettavaa") | Ennen kantamuutosta (pg_dump) |
| `claude/MALLIPOHJAT_hintavalinta_2026-11-05.md` | Kopioinnin/mallin hintavalinta 5.11. | Mallipohjatyö |
| `ROADMAP.md`, `todo.txt` | **Arkisto 17.11.2026 asti** (vaiheet 1–26, valmistuneet). Uudet vaiheet: vaihe-dokumentit + ALOITA_TASTA; tekemättömät: TEKEMATTOMAT_TYOT.md | Historia |
| `*.sql` (`claude/`) | Ajetut migraatiot ja peruutukset (kategoriat, varasto v2–v6) | Kantatyö |

---

## Projekti lyhyesti

Okkosen Puutuote Oy:lle rakennetaan selainpohjainen tarjousjärjestelmä joka korvaa vanhan Access-tietokannan. Stack: Supabase (tietokanta) + GitHub Pages (frontend). Kustannus ~0 €/kk.
Nykyään mukana myös myymäläkassa, kalenteri, laskutusseuranta, metsälog ja varasto (inventaario, varaston arvo, lukitus).

**Yrittäjä:** Tuomo (otuomo @ GitHub)
**Tyyli:** Rempseä, voi väittää vastaan jos on väärässä. Tuomo on verkkanen — suunnitellaan ensin, tehdään sitten.
**Käyttäjät:** Tuomo (omistaja), Sanna (toimisto, syöttää inventaarion), 2 työntekijää, Tomi (ylläpito/kehittäjä, työskentelee Clauden kanssa). Yhteinen tunnus myynti@okkosenpuutuote.com; rooleja ei ole (kaikilla kirjautuneilla kaikki oikeudet).

---

## Yritystiedot

| Kenttä | Arvo |
|--------|------|
| Nimi | Okkosen Puutuote Oy |
| Osoite | Sievintie 149, 85160 Rautio |
| Puhelin | 0500-360 741 |
| Email | myynti@okkosenpuutuote.com |
| Web | www.okkosenpuutuote.com |
| Y-tunnus | 3579911-5 |
| Logo | `/orders/okkonenlogopuu.svg` |

---

## Tekninen stack

| Asia | Arvo |
|------|------|
| Supabase URL | `https://iofjnoxvksbaqorqaydh.supabase.co` |
| Supabase-projekti | `hirsi-tarjous`, id `iofjnoxvksbaqorqaydh` (organisaatio Okkosen Puutuote) |
| Anon key | `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImlvZmpub3h2a3NiYXFvcnFheWRoIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzU4MjYzNjcsImV4cCI6MjA5MTQwMjM2N30.7aYtakimbUHcxyv6Jco2ggt4VdS2F68xydTbi9suAPo` |
| Repo | `https://github.com/otuomo/hirsi-tarjous` (julkinen) |
| GitHub Pages | `https://otuomo.github.io/hirsi-tarjous/` |
| Sivut | `/orders/`-kansiossa |
| Testit | `/tests/`-kansiossa (ohje `tests/README.md`) |

**Julkaisu (2026-11-19 alkaen, tarkennettu 2026-12-09):** Claude on yhdistetty repoon suoraan (Tomin oma GitHub-tili `Eltsu2013` on repon
collaborator ja Clauden GitHub-sovellus on asennettu OTuomo-tilille hirsi-tarjous-repolle). Repo liitetään chattiin (add_repo, push-oikeus).
Claude tekee muutokset gitillä ja pushaa **suoraan mainiin — vasta kun Tomi on hyväksynyt** (kysy joka kerta, selvästi omana kappaleenaan
viestin lopussa). `main`-haara julkaistaan GitHub Pagesiin automaattisesti (viive muutamia minuutteja), joten jokainen push mainiin menee
suoraan käyttäjille. Clauden työtilasta ei pääse otuomo.github.io:hon → julkaistun version tarkistaa Tomi selaimesta (versioleima, Ctrl+Shift+R).
Repo on **julkinen** — älä koskaan vie sinne salasanoja, service_role-avainta, oikeaa asiakas-/varastodataa tai muita salaisuuksia
(anon-avain on tarkoitettu julkiseksi; testidata synteettistä).

**Kantamuutokset:** vain Tomin hyväksynnällä, ensin varmuuskopio (pg_dump) ja testi PGlitellä (`tests/kanta/`). Ohjeet ja tarkistussäännöt ovat projektin dokumenteissa.

**Käsin lataus (jos joskus tarvitaan):** tiedostot GitHubiin **aina drag & drop** — ei copy-pastea, enkoodaus menee rikki!

**Kansio (2026-11-02):** kaikki sivut ja `auth-guard.js` kuuluvat repon **`orders/`-kansioon**. Drag & drop tehdään orders-kansion
sisältä (Add file → Upload files), EI repon juureen — kerran päivitetyt sivut päätyivät vahingossa juureen ja jouduttiin siirtämään.
Paikallinen `Documents\GitHub\hirsi-tarjous` on VANHA klooni (huhtikuu 2026) — älä muokkaa sitä; ota ajantasaiset tiedostot GitHubista.

**Versiostempeli (2026-09-28):** jokainen Claudelta toimitettu HTML-tiedosto
alkaa näkymättömällä kommentilla heti `<!DOCTYPE html>`:n jälkeen, esim.
`<!-- Claude-versio: 2026-09-28 20:15 -->`. Alun perin tämä esti vahingossa vanhan/väärän kopion
(esim. Downloads-kansion numeroidun duplikaatin) lataamisen GitHubiin käsin. Syntyi kun
`print_kalenteri.html` ja `print_quote.html` päätyivät vahingossa vanhoilla versioilla
ylikirjoitetuiksi GitHubissa (ks. `claude/CLAUDE_historia.md` "Vahingossa ylikirjoitetut tiedostot") —
molemmat jouduttiin palauttamaan git-historiasta. Käytäntö jatkuu myös suorien pushien kanssa,
koska leima näkyy myös selaimen "Näytä lähdekoodi" -näkymässä ja helpottaa tarkistamaan mikä versio on livenä.

**Dokumentaatio:** Clauden projektin dokumentit ovat totuudenlähde (Tomi ei pidä kopioita muualla). Repon `CLAUDE.md` on julkinen
lyhennelmä tästä hakemistosta (ilman varmuuskopioinnin yksityiskohtia). Repon `PROJEKTI.md` ja `todo` ovat vanhoja eikä niitä ylläpidetä.
**Dokumentointirutiini (Tomin sääntö 9.12.):** Claude muistuttaa välillä "Päivän päätteeksi muista sanoa: päivitä dokumentit." Kun Tomi sanoo sen:
päivitä `claude/ALOITA_TASTA.md`, työn oma dokumentti, `claude/TEKEMATTOMAT_TYOT.md` ja muuttuneet `claude/CLAUDE_*.md`-osat; lopuksi
aloituslause seuraavaan chattiin. Isot dokumentit kirjoitetaan projektiin tiedostosta (`project_write` + `local_path`), ei koko tekstiä viestissä.

---

## Tärkeimmät periaatteet (yksityiskohdat `claude/CLAUDE_muistisaannot.md`)

- Suunnitellaan ensin, koodataan vasta Tomin hyväksynnän jälkeen. Kysy aina kun jokin on epäselvää tai muutos voi vaikuttaa muualle.
- Kanta ensin (migraatio + PGlite-testi + pg_dump), sitten sivut. Sivujen pitää toimia myös ennen migraatiota, jos mahdollista.
- Jokainen muutos testataan: Playwright + mock-Supabase (`tests/`), kanta PGlitellä; lisäksi negatiivinen kontrolli (uusi testi vanhaa koodia vastaan).
- Jaetut tiedostot: `orders/auth-guard.js` (kirjautuminen) ja `orders/nav.js` (valikko, 28.12.2026: uusi sivu = yksi rivi sinne; muutoksen jälkeen `?v=`-numero joka sivulla). Muuten sivut ovat itsenäisiä (yhteiset laskentakaavat suunnitteilla). Käyttäjän tekstit DOM-kutsuilla tai `esc()`:llä, `.select()`-tarkistus kirjoituksissa.
- Älä kovakoodaa ALV-kerrointa, kategorioita tai koodivälejä. Viikot `YYYY-WW` nollatäytettynä. Päivämäärät ilman `toISOString()`-ansaa.
- Hinnastoon linkitetyn varastonimikkeen **nimi ja kategoria tulevat hinnastosta** (triggerit, migraatio v6).
- Tyylit: tumma teema (tarjous, myymälä, tarjoukset, hinnasto, asiakkaat), vaalea (kalenteri, todo, varasto) — ks. `claude/CLAUDE_sivut.md`.

## Kirjautuminen
`auth-guard.js` suojaa kaikki sivut ja lisää jokaiselle sivulle Kirjaudu ulos -napin (+ käyttäjän sähköpostin), `signOut({ scope: 'local' })`.
11.12.2026 poistettiin sivujen omat ylimääräiset uloskirjautumisnapit (varasto, laskutus, kalenteri, todo). **Tomi 11.12.: järjestelmä ei ole
kirjannut ketään yllättäen ulos — ongelma oli vain ylimääräiset napit.** Vanha kuvaus "uloskirjautuminen puuttuu / yllättävät uloskirjautumiset"
on vanhentunut (arkistoitu `claude/CLAUDE_historia.md`:hen).
