// Migraatio v8:n testit PGlitellä (hinnastoon linkitetyn nipun arvo metreistä). Ei koske oikeaan kantaan.
// Ajo:  cd tests/kanta && npm install && node test_v8.mjs
// Negatiivinen kontrolli:  node test_v8.mjs --ilman-v8   (uusien tarkistusten pitää kaatua)
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const HERE = dirname(fileURLToPath(import.meta.url));
const rd = (f) => readFileSync(join(HERE, f), 'utf8');
const NEG = process.argv.includes('--ilman-v8');
const results = [];
const check = (name, cond, info = '') => { results.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (cond ? '' : '  ← ' + JSON.stringify(info))); };
const db = new PGlite();
const q = async (sql, p) => (await db.query(sql, p)).rows;
const one = async (sql, p) => (await q(sql, p))[0];
const execErr = async (sql) => { try { await db.exec(sql); return null; } catch (e) { await db.exec('rollback'); return e.message; } };
const err = async (sql, p) => { try { await db.query(sql, p); return null; } catch (e) { return e.message; } };
const U = '00000000-0000-4000-8000-0000000000aa';
const id = (n) => '00000000-0000-4000-8000-' + String(n).padStart(12, '0');
const asUser = () => db.exec(`reset role; select set_config('request.jwt.claim.sub', '${U}', false); set role authenticated;`);
const asAdmin = () => db.exec('reset role;');

await db.exec('create role service_role');
for (const f of ['schema_v4.sql', 'varasto_migraatio_v5.sql', 'schema_v5_kytkenta.sql', 'varasto_migraatio_v6.sql', 'varasto_migraatio_v7.sql']) await db.exec(rd(f));
// Oikeassa kannassa myös service_role saa kutsua funktiota
await db.exec('grant execute on function public.stock_value_lines(date) to service_role');

// ─── Siemen ───────────────────────────────────────────────────────────────
// n = tuote id(100+n), nimike id(200+n), nippu id(300+n)
const T = {
  jm: 1, m: 2, iso: 3, kpl: 4, m2: 5, cubic: 6, tyhja: 7, eihintaa: 8, monta: 9,
  oma: 20, omaEi: 21, pala: 22, rulla: 23, pelti: 24, kara: 25, palaJm: 26, laatta: 27, omaPituus: 28
};
await db.exec(`
insert into auth.users values ('${U}') on conflict do nothing;
insert into product_categories (name, code_from, code_to, pricing_default, stock_mode, sort_order) values
 ('Sahatavara', 1000, 1999, 'simple', 'lot_length', 20), ('Höylätty', 3000, 3999, 'cubic', 'lot_length', 30),
 ('Tarvikkeet', 5000, 5999, 'simple', 'piece', 50) on conflict do nothing;`);
const prod = (k, code, name, unit, cat, model, osto, kuutio, kpl = 1, lev = null, pak = null) =>
  db.query(`insert into products (id, code, name, unit, category, pricing_model, ostohinta, kuutiohinta, kpl, aihio_leveys, aihio_paksuus) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)`,
    [id(100 + T[k]), code, name, unit, cat, model, osto, kuutio, kpl, lev, pak]);
await prod('jm', '1030', 'MIT 48x148', 'jm', 'Sahatavara', 'simple', 2.44, null);
await prod('m', '1031', 'MIT 48x98', 'm', 'Sahatavara', 'simple', 1.5, null);
await prod('iso', '1032', 'MIT 48x198', ' JM ', 'Sahatavara', 'simple', 3.1, null);
await prod('kpl', '1033', 'Pilari 98x98', 'Kpl', 'Sahatavara', 'simple', 12, null);
await prod('m2', '1034', 'Terassielementti', 'm²', 'Sahatavara', 'simple', 20, null);
await prod('cubic', '3103', 'Karapuu 134', 'jm', 'Höylätty', 'cubic', null, 280, 1, 150, 50);
await prod('tyhja', '1035', 'Lauta ilman yksikköä', null, 'Sahatavara', 'simple', 5, null);
await prod('eihintaa', '1036', 'Lauta ilman hintaa', 'jm', 'Sahatavara', 'simple', null, null);
await prod('monta', '1037', 'Lauta 20x95', 'jm', 'Sahatavara', 'simple', 0.8, null);
await prod('pala', '5000', 'Kulmarauta', 'Kpl', 'Tarvikkeet', 'simple', 4.27, null, 10);
await prod('rulla', '5001', 'Tiivistenauha', 'jm', 'Tarvikkeet', 'simple', 0.34, null);
await prod('pelti', '5002', 'Räystäspelti', 'jm', 'Tarvikkeet', 'simple', 2.5, null);
await prod('kara', '3104', 'Karapuu pituustavarana', 'jm', 'Höylätty', 'cubic', null, 280, 1, 150, 50);
await prod('laatta', '5003', 'XPS-levy', 'm²', 'Tarvikkeet', 'simple', 8, null);
const item = (k, name, kind, linked, w = null, t = null, cost = null) =>
  db.query(`insert into stock_items (id, name, kind, unit, product_id, width_mm, thickness_mm, unit_cost, created_by) values ($1,$2,$3,'kpl',$4,$5,$6,$7,$8)`,
    [id(200 + T[k]), name, kind, linked ? id(100 + T[k]) : null, w, t, cost, U]);
const lotItem = async (k, name, w, t, linked, rows, cost = null) => {
  await item(k, name, 'lot_length', linked, w, t, cost);
  for (const [i, lot] of rows.entries()) {
    const lid = id(300 + T[k] * 10 + i);
    await db.query(`insert into stock_lots (id, item_id, package_no, arrived_on, created_by) values ($1,$2,$3,public.fi_today() - 5,$4)`, [lid, id(200 + T[k]), k + '-' + i, U]);
    for (const [qty, len] of lot) await db.query(`insert into stock_movements (item_id, lot_id, length_mm, qty, reason, created_by, happened_on) values ($1,$2,$3,$4,'saapuminen',$5, public.fi_today() - 5)`, [id(200 + T[k]), lid, len, qty, U]);
  }
};
await lotItem('jm', 'MIT 48x148', 148, 48, true, [[[100, 4800]]]);
await lotItem('m', 'MIT 48x98', 98, 48, true, [[[10, 3000]]]);
await lotItem('iso', 'MIT 48x198', 198, 48, true, [[[10, 6000]]]);
await lotItem('kpl', 'Pilari 98x98', 98, 98, true, [[[8, 2400]]]);
await lotItem('m2', 'Terassielementti', 600, 30, true, [[[5, 2000]]]);
await lotItem('cubic', 'Karapuu 134', 150, 50, true, [[[100, 4800]]]);
await lotItem('tyhja', 'Lauta ilman yksikköä', 95, 20, true, [[[4, 3000]]]);
await lotItem('eihintaa', 'Lauta ilman hintaa', 95, 20, true, [[[4, 3000]]]);
await lotItem('monta', 'Lauta 20x95', 95, 20, true, [[[50, 3000], [30, 4200]], [[20, 5100]]]);
await lotItem('oma', '50x150', 150, 50, false, [[[100, 4800]]], 280);
await lotItem('omaEi', '25x175', 175, 25, false, [[[50, 4200]]]);
for (const [k, name, kind, linked, cost, qty, len] of [
  ['pala', 'Kulmarauta', 'piece', true, null, 11, null], ['rulla', 'Tiivistenauha', 'piece', true, null, 1650, null],
  ['pelti', 'Räystäspelti', 'length_piece', true, null, 5, 2700], ['kara', 'Karapuu pituustavarana', 'length_piece', true, null, 2, 5000],
  ['laatta', 'XPS-levy', 'piece', true, null, 7, null], ['omaPituus', 'Huopakaton pelti', 'length_piece', false, 3, 4, 2000]
]) {
  await item(k, name, kind, linked, null, null, cost);
  await db.query(`insert into stock_movements (item_id, length_mm, qty, reason, created_by, happened_on) values ($1,$2,$3,'korjaus',$4, public.fi_today() - 5)`, [id(200 + T[k]), len, qty, U]);
}

const lines = async () => Object.fromEntries((await q('select * from stock_value_lines(null)')).map((x) => [Object.keys(T).find((k) => id(200 + T[k]) === x.item_id), x]));
const fnInfo = () => one(`select md5(prosrc) h, proacl::text acl, provolatile v, prosecdef sd, proconfig::text c, (select count(*)::int from pg_proc where proname = 'stock_value_lines') n from pg_proc where proname = 'stock_value_lines'`);
const rows = () => one(`select (select count(*) from products)::int p, (select count(*) from stock_items)::int i, (select count(*) from stock_lots)::int l, (select count(*) from stock_movements)::int m, (select sum(qty) from stock_balances)::int s`);
const LINKED = ['jm', 'm', 'iso', 'kpl', 'm2', 'cubic', 'tyhja', 'eihintaa', 'monta'];
const OTHER = ['oma', 'omaEi', 'pala', 'rulla', 'pelti', 'kara', 'laatta', 'omaPituus'];
const same = (a, b, ks) => ks.filter((k) => JSON.stringify(a[k]) !== JSON.stringify(b[k]));

// ─── Ennen v8: vika näkyy ─────────────────────────────────────────────────
await asUser();
const old = await lines();
check('Siemen: kaikki rivit arvoraportissa', Object.keys(old).length === LINKED.length + OTHER.length, Object.keys(old));
check('Ennen v8: linkitetty jm-nippu lasketaan väärin kappaleina (244 €)', Number(old.jm.value) === 244 && old.jm.basis === 'kpl', old.jm);
await asAdmin();
const fnOld = await fnInfo(), rowsOld = await rows();

// ─── Migraatio ────────────────────────────────────────────────────────────
if (!NEG) { const e = await execErr(rd('varasto_migraatio_v8.sql')); check('Migraatio v8 menee läpi', e === null, e); if (e) process.exit(1); }
const fnNew = await fnInfo();
check('Funktioita yhä yksi, oikeudet ja asetukset samat', fnNew.n === 1 && fnNew.acl === fnOld.acl && fnNew.v === fnOld.v && fnNew.sd === fnOld.sd && fnNew.c === fnOld.c, [fnOld, fnNew]);
check('Migraatio ei muuta rivejä eikä saldoja', JSON.stringify(await rows()) === JSON.stringify(rowsOld));
await asUser();
const v8 = await lines();
let x = v8.jm; check('€/jm: 100 kpl × 4,8 m × 2,44 = 1 171,20 €', Number(x.value) === 1171.2 && Number(x.amount) === 480 && x.basis === 'jm' && x.unit === 'jm' && x.qty === 100, x);
check('€/jm: hinta hinnastosta, ei varoitusta eikä puutetta', Number(x.unit_price) === 2.44 && x.price_source === 'ostohinta' && x.warn === null && x.missing_reason === null, x);
x = v8.m; check('€/m: 10 × 3 m × 1,50 = 45 €', Number(x.value) === 45 && x.basis === 'jm', x);
x = v8.iso; check('Yksikkö " JM " tunnistetaan: 60 × 3,10 = 186 €', Number(x.value) === 186 && x.basis === 'jm', x);
x = v8.monta; check('Kaksi nippua, kolme pituutta: 378 jm × 0,80 = 302,40 €', Number(x.amount) === 378 && Number(x.value) === 302.4 && x.lots === 2 && x.qty === 100, x);
x = v8.eihintaa; check('€/jm ilman hintaa: määrä 12 jm, "Ostohinta puuttuu"', x.value === null && x.missing_reason === 'Ostohinta puuttuu' && Number(x.amount) === 12 && x.basis === 'jm', x);
x = v8.m2; check('€/m²: ennallaan kappaleina, mutta varoitus', Number(x.value) === 100 && x.basis === 'kpl' && /Nippu laskettu kappaleina, mutta ostohinta on €\/m² — tarkista arvo/.test(x.warn || ''), x);
check('€/kpl: 8 × 12 = 96 €, rivi ennallaan, ei varoitusta', Number(v8.kpl.value) === 96 && v8.kpl.warn === null && same(old, v8, ['kpl']).length === 0, v8.kpl);
check('Kuutiohinta: 3,6 m³ × 280 = 1 008 €, rivi ennallaan', Number(v8.cubic.value) === 1008 && same(old, v8, ['cubic']).length === 0, v8.cubic);
check('Ilman yksikköä: kappaleina kuten ennen', same(old, v8, ['tyhja']).length === 0, v8.tyhja);
check('Muut rivit täsmälleen ennallaan (' + OTHER.length + ' kpl, kaikki sarakkeet)', same(old, v8, OTHER).length === 0, same(old, v8, OTHER));
check('Kappaletavara €/jm (rullat metreinä): 1650 × 0,34 = 561 €', Number(v8.rulla.value) === 561, v8.rulla);
check('Kappaletavara €/m²: ei nippuvaroitusta', v8.laatta.warn === null, v8.laatta);

// Lukitus ja aiempi päivä samalla laskennalla
const empty = (await q('select * from stock_value_lines(public.fi_today() - 6)')).length;
check('Päivä ennen saapumista: ei rivejä', empty === 0, empty);
const lock = (await one('select stock_lock_inventory(public.fi_today() - 1) j')).j;
x = await one('select value::float v, amount::float a, basis, unit from stock_inventory_lock_lines where lock_id = $1 and item_id = $2', [lock.lock_id, id(200 + T.jm)]);
check('Lukitus tallentaa nipun arvon 1 171,20 € / 480 jm', x.v === 1171.2 && x.a === 480 && x.basis === 'jm' && x.unit === 'jm', x);
const sum = Object.values(v8).reduce((s, l) => s + Number(l.value || 0), 0);
check('Lukituksen summa = rivien summa', Math.abs(Number(lock.total) - sum) < 1e-6, [lock.total, sum]);
await db.exec('reset role; set role anon;');
check('anon ei voi kutsua', /permission denied/.test(await err('select * from stock_value_lines(null)') || ''));
await asAdmin();

if (!NEG) {
  // ─── Turvatarkistukset ──────────────────────────────────────────────────
  check('Toinen ajo pysähtyy', /v8 keskeytetty: stock_value_lines on muuttunut/.test(await execErr(rd('varasto_migraatio_v8.sql')) || ''));
  check('Pysähtynyt ajo ei muuta funktiota', (await fnInfo()).h === fnNew.h);
  let e = await execErr(rd('varasto_migraatio_v8_peruutus.sql'));
  check('Peruutus menee läpi ja palauttaa alkuperäisen funktion merkilleen', e === null && (await fnInfo()).h === fnOld.h && (await fnInfo()).acl === fnOld.acl, e);
  await asUser(); const back = await lines(); await asAdmin();
  check('Peruutus: kaikki rivit kuten ennen v8:aa', same(old, back, [...LINKED, ...OTHER]).length === 0);
  check('Peruutus ei muuta lukitusta', (await one('select value::float v from stock_inventory_lock_lines where lock_id = $1 and item_id = $2', [lock.lock_id, id(200 + T.jm)])).v === 1171.2);
  // Rikottu v8, joka muuttaisi myös muita rivejä → pitää peruuntua kokonaan
  const broken = rd('varasto_migraatio_v8.sql').replace("when b.product_id is null then b.unit_cost", "when b.product_id is null then b.unit_cost * 2");
  e = await execErr(broken);
  check('Jos muun rivin arvo muuttuisi, koko ajo peruuntuu', /v8 keskeytetty: \d+ muun rivin arvo muuttuisi/.test(e || '') && (await fnInfo()).h === fnOld.h, e);
  e = await execErr(rd('varasto_migraatio_v8.sql'));
  await asUser();
  check('v8 uudelleen peruutuksen jälkeen', e === null && same(v8, await lines(), [...LINKED, ...OTHER]).length === 0, e);
}
const ok = results.filter(Boolean).length; console.log(`\n${ok}/${results.length} OK`); process.exit(ok === results.length ? 0 : 1);
