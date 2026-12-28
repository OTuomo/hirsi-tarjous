/**
 * nav.js — Okkosen Puutuote: yhteinen ☰-valikko kaikille sivuille (28.12.2026)
 *
 * Valikon sisältö on VAIN tässä tiedostossa. Uusi sivu = yksi rivi SIVUT-listaan.
 * Sama periaate kuin Peltityön ohjelmassa, mutta tiedostot ovat erilliset: älä kopioi sivulistaa projektista toiseen.
 *
 * Sivulla tarvitaan:
 *   <div class="nav-dropdown" id="navDropdown"><a class="nav-item" href="etusivu.html">🏠 Etusivu</a></div>
 *   <script src="nav.js?v=N"></script>     heti valikon jälkeen
 * Linkki divin sisällä näkyy vain, jos nav.js ei lataudu. Avaus, sulku ja ulkoasu (.nav-item) ovat sivun omia.
 * Kun tämä tiedosto muuttuu, nosta ?v=N kaikilla sivuilla (tests/valikko tarkistaa, että numero on sama joka sivulla).
 *
 * ROOLIT: käyttäjän rooli on Supabasessa kentässä app_metadata.app_role, jota käyttäjä ei voi itse muuttaa.
 *   (ei roolia) = toimisto, näkee kaikki toimiston sivut (tilanne 28.12.2026: kenelläkään ei ole roolia)
 *   'driver'    = kuski,    'worker' = työntekijä (sivut vahvistetaan Tuomolta ennen käyttöönottoa)
 *   tuntematon rooli = ei näe mitään
 * VALIKKO EI OLE LUKKO: piilotetulle sivulle pääsee osoitteella. Oikea suoja on kannan RLS-säännöissä.
 */
(function () {
  'use strict';

  const TOIMISTO = 'office', TYONTEKIJA = 'worker', KUSKI = 'driver';

  const SIVUT = [
    { href: 'etusivu.html',    label: '🏠 Etusivu',      roolit: [TOIMISTO, TYONTEKIJA] },
    { href: 'asiakkaat.html',  label: '👤 Asiakkaat',    roolit: [TOIMISTO] },
    { href: 'hinnasto.html',   label: '📦 Hinnasto',     roolit: [TOIMISTO] },
    { href: 'tarjoukset.html', label: '📋 Tarjoukset',   roolit: [TOIMISTO] },
    { href: 'tarjous.html',    label: '✏️ Uusi tarjous', roolit: [TOIMISTO] },
    { href: 'myymala.html',    label: '🏪 Myymälä',      roolit: [TOIMISTO] },
    { href: 'varasto.html',    label: '🏗️ Varasto',      roolit: [TOIMISTO, TYONTEKIJA] },
    { href: 'kalenteri.html',  label: '📅 Kalenteri',    roolit: [TOIMISTO, TYONTEKIJA] },
    { href: 'todo.html',       label: '✅ Muistilista',  roolit: [TOIMISTO, TYONTEKIJA] },
    { href: 'laskutus.html',   label: '💰 Laskutus',     roolit: [TOIMISTO] },
    { href: 'metsalog.html',   label: '🌲 Metsälog',     roolit: [TOIMISTO] },
    { href: 'metsalog_kuskit.html', label: '🌲 Kuormat', roolit: [KUSKI] },
  ];

  // Cloudflare näyttää osoitteet ilman päätettä (/tarjoukset), joten .html lisätään vertailua varten
  let nykyinen = (location.pathname.split('/').pop() || 'etusivu.html').toLowerCase();
  if (!nykyinen.endsWith('.html')) nykyinen += '.html';

  function rooliKayttajasta(user) {
    return (user && user.app_metadata && user.app_metadata.app_role) || TOIMISTO;
  }
  function sivutRoolille(rooli) {
    return SIVUT.filter(s => s.roolit.includes(rooli));
  }

  function piirra(rooli) {
    const dd = document.getElementById('navDropdown');
    if (!dd) return;
    dd.replaceChildren(...sivutRoolille(rooli).map(s => {
      const a = document.createElement('a');
      a.className = 'nav-item';
      a.href = s.href;
      a.textContent = s.label;
      if (s.href === nykyinen) { a.classList.add('current'); a.setAttribute('aria-current', 'page'); }
      return a;
    }));
  }

  // Muut sivut (etusivun linkit) lukevat saman listan täältä
  window.OKK_VALIKKO = { rooliKayttajasta, sivutRoolille };

  // Heti toimiston valikko, ja oikea rooli kun kirjautuminen on tarkistettu (sivu on siihen asti piilossa).
  // Osa sivuista lataa auth-guard.js:n vasta lopussa, joten _authReady haetaan vasta sivun latauduttua.
  piirra(TOIMISTO);
  function roolinMukaan() {
    if (!window._authReady) return;
    window._authReady.then(session => piirra(rooliKayttajasta((session && session.user) || window._currentUser)));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', roolinMukaan);
  else roolinMukaan();
})();
