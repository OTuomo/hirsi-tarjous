// Migraatio v5:n testit PGlitellä (oikea Postgres selaimen/Noden sisällä, ei koske oikeaan kantaan).
// Ajo:  cd tests/kanta && npm install && node test_v5.mjs
// Lisäksi voi ajaa oikean datan kopiolla:  node test_v5.mjs --data polku/data.json  (ei repoon — repo on julkinen)
import { PGlite } from '@electric-sql/pglite';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const SCHEMA = readFileSync(join(HERE, 'schema_v4.sql'), 'utf8');
const MIGRATION = readFileSync(join(HERE, 'varasto_migraatio_v5.sql'), 'utf8');
const results = [];
const check = (name, cond, info = '') => { results.push([name, !!cond]); console.log((cond ? 'PASS ' : 'FAIL ') + name + (cond ? '' : '  ← ' + JSON.stringify(info))); };

const db = new PGlite();
const q = async (sql, params) => (await db.query(sql, params)).rows;
const one = async (sql, params) => (await q(sql, params))[0];
async function err(sql, params) { try { await db.query(sql, params); return null; } catch (e) { return e.message; } }
const asUser = (uid) => db.exec(`reset role; select set_config('request.jwt.claim.sub', '${uid}', false); set role authenticated;`);
const asAdmin = () => db.exec('reset role;');

// ─── Siemen (v4-tila) ──────────────────────────────────────────────────────
const U = '00000000-0000-4000-8000-0000000000aa';
const id = (n) => '00000000-0000-4000-8000-' + String(n).padStart(12, '0');
const P = { rulla: id(101), alusta: id(102), pkt: id(103), pelti: id(104), kara: id(105), kyna: id(106), pan1: id(107), pan2: id(108) };
const I = { rulla: id(201), alusta: id(202), pkt: id(203), pelti: id(204), kara: id(205), kyna: id(206), vanha: id(207), n200: id(208), n175: id(209), ruuvi: id(210) };
const LOT = { a: id(301), b: id(302), c: id(303) };
const L1 = id(401);

try { await db.exec(SCHEMA); } catch (e) { console.error('Rakenteen luonti epäonnistui:', e.message); process.exit(1); }
await db.exec(`
insert into auth.users values ('${U}');
insert into product_categories (name, code_from, code_to, pricing_default, stock_mode, sort_order) values
 ('Hirret', 2000, 2999, 'cubic', 'lot_length', 10), ('Höylätty', 3000, 3999, 'cubic', 'lot_length', 30),
 ('Pienrauta', 4000, 4999, 'simple', 'piece', 40), ('Tarvikkeet', 5000, 5999, 'simple', 'piece', 50), ('Kattotarvikkeet', 7000, 7999, 'simple', 'piece', 70);
insert into products (id, code, name, unit, category, pricing_model, ostohinta, kuutiohinta, kpl, aihio_leveys, aihio_paksuus) values
 ('${P.rulla}', '4000', 'Rullasalpa', 'Kpl', 'Pienrauta', 'simple', 4.27, null, 1, null, null),
 ('${P.alusta}', '5004', 'Kiukaan asennusalusta Narvi', 'kpl', 'Tarvikkeet', 'simple', null, null, 1, null, null),
 ('${P.pkt}', '4010', 'Ruuvi 5x50 (pkt)', 'Kpl', 'Pienrauta', 'simple', 20, null, 10, null, null),
 ('${P.pelti}', '7000', 'Räystäspelti', 'jm', 'Kattotarvikkeet', 'simple', 2.5, null, 1, null, null),
 ('${P.kara}', '3103', 'Karapuu 134', 'jm', 'Höylätty', 'cubic', null, 280, 1, 150, 50),
 ('${P.kyna}', '5030', 'Mainoskynä', 'kpl', 'Tarvikkeet', 'simple', 0, null, 1, null, null),
 ('${P.pan1}', '3059', 'Paneeli 17x169', 'jm', 'Höylätty', 'cubic', null, 270, 1, 25, 175),
 ('${P.pan2}', '3060', 'Piilupaneeli 17x169', 'jm', 'Höylätty', 'cubic', null, 275, 1, 175, 25);
insert into stock_locations (id, name, created_by) values ('${L1}', 'Hylly 1', '${U}');
insert into stock_items (id, name, kind, unit, product_id, category, unit_cost, width_mm, thickness_mm, created_by) values
 ('${I.rulla}', 'Rullasalpa', 'piece', 'Kpl', '${P.rulla}', 'Pienrauta', null, null, null, '${U}'),
 ('${I.alusta}', 'Kiukaan asennusalusta Narvi', 'piece', 'kpl', '${P.alusta}', 'Tarvikkeet', null, null, null, '${U}'),
 ('${I.pkt}', 'Ruuvi 5x50 (pkt)', 'piece', 'kpl', '${P.pkt}', 'Pienrauta', null, null, null, '${U}'),
 ('${I.pelti}', 'Räystäspelti', 'length_piece', 'kpl', '${P.pelti}', 'Kattotarvikkeet', null, null, null, '${U}'),
 ('${I.kara}', 'Karapuu 134', 'length_piece', 'kpl', '${P.kara}', 'Höylätty', null, null, null, '${U}'),
 ('${I.kyna}', 'Mainoskynä', 'piece', 'kpl', '${P.kyna}', 'Tarvikkeet', null, null, null, '${U}'),
 ('${I.vanha}', 'Huopakaton räystäspelti', 'length_piece', 'kpl', null, null, null, null, null, '${U}'),
 ('${I.n200}', '100x200', 'lot_length', 'kpl', null, null, 300, 200, 100, '${U}'),
 ('${I.n175}', '25x175', 'lot_length', 'kpl', null, null, null, 175, 25, '${U}'),
 ('${I.ruuvi}', 'Testiruuvi <b>', 'piece', 'kpl', null, 'Pienrauta', 0.15, null, null, '${U}');
insert into stock_lots (id, item_id, package_no, arrived_on, created_by) values
 ('${LOT.a}', '${I.n200}', 'A1', current_date - 30, '${U}'), ('${LOT.b}', '${I.n200}', 'B2', current_date - 30, '${U}'), ('${LOT.c}', '${I.n175}', 'C3', current_date - 30, '${U}');
`);
// Kirjaukset v4:ssä: tallennusaika 9 päivää sitten, yksi tarkalleen 20.11. klo 23.30 UTC (= 21.11. Suomen aikaa)
const mv = (item, qty, reason, extra = {}) => ({ item, qty, reason, ...extra });
const seed = [
  mv(I.rulla, 12, 'korjaus', { loc: L1, at: "'2026-11-20 23:30:00+00'" }), mv(I.rulla, 3, 'korjaus'),
  mv(I.alusta, 3, 'korjaus'), mv(I.pkt, 2, 'korjaus'),
  mv(I.pelti, 3, 'korjaus', { len: 2500 }), mv(I.pelti, 2, 'korjaus', { len: 3000 }),
  mv(I.kara, 2, 'korjaus', { len: 5000 }), mv(I.kyna, 5, 'korjaus'), mv(I.vanha, 4, 'korjaus', { len: 2000 }),
  mv(I.n200, 10, 'saapuminen', { lot: LOT.a, len: 6000 }), mv(I.n200, 4, 'saapuminen', { lot: LOT.b, len: 4500 }),
  mv(I.n175, 50, 'saapuminen', { lot: LOT.c, len: 4200 }), mv(I.ruuvi, 100, 'saapuminen')
];
for (const m of seed) {
  await db.query(`insert into stock_movements (item_id, lot_id, length_mm, location_id, qty, reason, created_by, created_at)
    values ($1, $2, $3, $4, $5, $6, '${U}', ${m.at || "now() - interval '9 days'"})`, [m.item, m.lot || null, m.len || null, m.loc || null, m.qty, m.reason]);
}
const before = await one('select count(*)::int n, sum(qty)::int s from stock_balances');

// ─── Migraatio ─────────────────────────────────────────────────────────────
let migErr = null; try { await db.exec(MIGRATION); } catch (e) { migErr = e.message; }
check('Migraatio menee läpi', !migErr, migErr);
if (migErr) process.exit(1);
const after = await one('select count(*)::int n, sum(qty)::int s from stock_balances');
check('Saldot koskemattomat migraatiossa', before.n === after.n && before.s === after.s, { before, after });
const today = (await one('select public.fi_today()::text d')).d;
const dayAgo = async (n) => (await one(`select (public.fi_today() - ${n})::text d`)).d;
const d1 = await dayAgo(1), d2 = await dayAgo(2), d3 = await dayAgo(3), d5 = await dayAgo(5), d9 = await dayAgo(9), d12 = await dayAgo(12);

// 1. Tapahtumapäivä
let r = await one(`select happened_on::text d from stock_movements where created_at = '2026-11-20 23:30:00+00'`);
check('Vanha kirjaus: tapahtumapäivä Suomen ajan mukaan (20.11. 23.30 UTC → 21.11.)', r.d === '2026-11-21', r);
r = await one(`select count(*)::int n from stock_movements where happened_on = $1`, [d9]);
check('Vanhat kirjaukset saivat tallennuspäivänsä', r.n === seed.length - 1, r);
r = await one(`select is_nullable from information_schema.columns where table_name = 'stock_movements' and column_name = 'happened_on'`);
check('happened_on on pakollinen', r.is_nullable === 'NO');
check('Kirjauksia ei voi edelleenkään muokata', /ei voi muokata/.test(await err(`update stock_movements set qty = 99 where item_id = '${I.kyna}'`) || ''));

await asUser(U);
await q(`insert into stock_movements (item_id, qty, reason, ref) values ($1, 1, 'saapuminen', 'testi')`, [I.ruuvi]);
r = await one(`select happened_on::text d from stock_movements where ref = 'testi'`);
check('Uusi kirjaus ilman päivää → tänään', r.d === today, r);
check('Tuleva päivä torjutaan', /tulevaisuudessa/.test(await err(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, 1, 'saapuminen', public.fi_today() + 1)`, [I.ruuvi]) || ''));
check('Liian vanha päivä torjutaan (< 2020)', /happened_chk/.test(await err(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, 1, 'saapuminen', '2019-12-31')`, [I.ruuvi]) || ''));
await q(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, -1, 'myynti', $2)`, [I.ruuvi, today]); // palautetaan 100:aan

// 2. Arvo (sama data kuin selaintestissä → 641,80 €)
const vl = async (day) => q(`select * from public.stock_value_lines(${day ? `'${day}'` : 'null'})`);
let lines = await vl(null);
const byName = (ls, n) => ls.find((x) => x.item_name === n);
const total = (ls) => Math.round(ls.reduce((s, x) => s + Number(x.value || 0), 0) * 100) / 100;
check('Kokonaisarvo tänään 641,80 €', total(lines) === 641.8, total(lines));
check('Hinta puuttuu 4 nimikkeeltä', lines.filter((x) => x.missing_reason).length === 4, lines.filter((x) => x.missing_reason).map((x) => x.item_name));
let x = byName(lines, 'Rullasalpa'); check('Rullasalpa 15 kpl × 4,27', x.qty === 15 && Number(x.value) === 64.05 && x.unit === 'kpl' && x.basis === 'kpl', x);
x = byName(lines, 'Ruuvi 5x50 (pkt)'); check('Pakkauskoko 10 → varoitus', /Pakkauskoko 10 kpl/.test(x.warn || '') && Number(x.value) === 40, x);
x = byName(lines, 'Räystäspelti'); check('Pituustavara €/jm 13,5 jm → 33,75', x.basis === 'jm' && Number(x.amount) === 13.5 && Number(x.value) === 33.75, x);
x = byName(lines, 'Karapuu 134'); check('Kuutiohintainen pituustavara 0,075 m³ → 21', x.basis === 'm3' && x.unit === 'm³' && Number(x.amount) === 0.075 && Number(x.value) === 21 && /aihiomitoista 50 × 150 mm/.test(x.warn), x);
x = byName(lines, '100x200'); check('Nippu 1,56 m³ × 300 = 468, 2 nippua', Number(x.m3) === 1.56 && Number(x.value) === 468 && x.lots === 2, x);
x = byName(lines, 'Testiruuvi <b>'); check('Oma nimike 100 × 0,15 = 15', Number(x.value) === 15, x);
x = byName(lines, 'Mainoskynä'); check('Ostohinta 0 → puuttuu', x.value === null && x.missing_reason === 'Ostohinta puuttuu', x);
x = byName(lines, 'Kiukaan asennusalusta Narvi'); check('Ohje: Hinnasto → tuote 5004 → Ostohinta', x.fix === 'Hinnasto → tuote 5004 → Ostohinta', x);
x = byName(lines, 'Huopakaton räystäspelti'); check('Ohje: varaston nimike €/jm', /Huopakaton räystäspelti → Ostohinta \(€\/jm\)/.test(x.fix), x);
x = byName(lines, '25x175'); check('Nipun ehdokkaat samalla aihiomitalla kumpi päin tahansa', x.candidates.map((c) => c.code).join(',') === '3059,3060' && Number(x.m3).toFixed(5) === '0.91875', x);
check('Linkitetyllä/ei-nipulla ei ehdokkaita', byName(lines, 'Rullasalpa').candidates.length === 0);
// Selaintestin (tests/varastoarvo) kiinteä data = tämän funktion tulos → pysyvät samoina
{
  const FIX = join(HERE, '..', 'varastoarvo', 'value_lines_fixture.json');
  const toNum = (v) => (typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v) ? Number(v) : v);
  const NUMS = ['jm', 'm3', 'amount', 'unit_price', 'value'];
  const norm = lines.map((l) => Object.fromEntries(Object.entries(l).map(([k, v]) => [k, NUMS.includes(k) ? (v === null ? null : Number(v)) : toNum(v)])))
    .sort((a, b) => a.item_name.localeCompare(b.item_name));
  if (process.argv.includes('--write-fixture')) { writeFileSync(FIX, JSON.stringify(norm, null, 1) + '\n'); console.log('(kirjoitettu ' + FIX + ')'); }
  check('Selaintestin kiinteä data vastaa kannan funktiota', existsSync(FIX) && JSON.stringify(JSON.parse(readFileSync(FIX, 'utf8'))) === JSON.stringify(norm), 'aja: node test_v5.mjs --write-fixture');
}
r = await q(`select item_id, sum(qty)::int q from stock_balance_lines group by 1`);
check('Tämän päivän määrät = nykyiset saldot (stock_balance_lines)', r.every((b) => lines.find((l) => l.item_id === b.item_id)?.qty === b.q) && r.length === lines.length, { r: r.length, l: lines.length });

// 3. Takautuvat kirjaukset
await q(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, -2, 'myynti', $2)`, [I.rulla, d2]);
r = await one(`select qty from stock_value_lines($1) where item_id = $2`, [d3, I.rulla]);
check('Saldo päivälle ennen myyntiä 15', r.qty === 15, r);
r = await one(`select qty from stock_value_lines($1) where item_id = $2`, [d2, I.rulla]);
check('Saldo myyntipäivänä 13', r.qty === 13, r);
check('Takautuva otto ennen saapumista torjutaan', /Saldo ei riitä päivänä/.test(await err(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, -5, 'myynti', $2)`, [I.ruuvi, d12]) || ''));
// Ei paikkaa: 3 kpl (9 pv sitten), −2 (2 pv sitten) → otto −2 viisi päivää sitten veisi myöhemmän saldon miinukselle
const e1 = await err(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, -2, 'myynti', $2)`, [I.rulla, d5]);
check('Takautuva otto, joka veisi myöhemmän saldon miinukselle, torjutaan', /Saldo ei riitä päivänä/.test(e1 || ''), e1);

// stock_count menneelle päivälle: ei paikkaa -saldo d5 = 3, laskettu 4 → +1 d5:lle
r = await one(`select stock_count($1, null, 4, null, 'Inventaario 12/2026', null, $2::date) j`, [I.rulla, d5]);
check('stock_count päivälle: vertaa sen päivän saldoon (3 → 4, +1)', r.j.before === 3 && r.j.diff === 1 && r.j.day === d5, r.j);
r = await one(`select qty from stock_balances where item_id = $1 and location_id is null`, [I.rulla]);
check('Nykyinen saldo päivittyy erotuksella (3 + 1 − 2 = 2)', r.qty === 2, r);
r = await one(`select happened_on::text d, ref from stock_movements where item_id = $1 and reason = 'korjaus' order by created_at desc limit 1`, [I.rulla]);
check('Korjauksen päivä = valittu päivä', r.d === d5 && r.ref === 'Inventaario 12/2026', r);
r = await one(`select stock_count(p_item_id => $1, p_location_id => null, p_counted_qty => 2, p_ref => 'Inventaario') j`, [I.rulla]);
check('stock_count vanhoilla parametreilla (ilman päivää) toimii: tänään, 2 → 2, ei kirjausta', r.j.diff === 0 && r.j.day === today, r.j);
check('stock_count tulevalle päivälle torjutaan', /tulevaisuudessa/.test(await err(`select stock_count($1, null, 1, null, null, null, public.fi_today() + 1)`, [I.rulla]) || ''));

// stock_receive_lot: kirjausten päivä = saapumispäivä
r = await one(`select stock_receive_lot($1, 'D4', null, $2::date, null, '[{"length_mm": 3000, "qty": 5}]'::jsonb) id`, [I.n200, d3]);
const lotD = r.id;
r = await one(`select happened_on::text d from stock_movements where lot_id = $1`, [lotD]);
check('Uuden nipun kirjaus saapumispäivälle', r.d === d3, r);

// Poistettu nippu: mukana päivinä ennen poistoa
await q(`update stock_lots set deleted_at = now() where id = $1`, [lotD]);
r = await one(`select lots from stock_value_lines(null) where item_id = $1`, [I.n200]);
check('Tänään poistettu nippu ei ole tämän päivän arvossa', r.lots === 2, r);
r = await one(`select lots from stock_value_lines($1) where item_id = $2`, [d1, I.n200]);
check('…mutta on eilisen arvossa', r.lots === 3, r);

// 4. Lukitus
check('anon ei voi lukita', /permission denied/.test(await (async () => { await db.exec('reset role; set role anon;'); const e = await err(`select stock_lock_inventory(public.fi_today() - 1)`); await asUser(U); return e; })() || ''));
check('Tulevaa päivää ei voi lukita', /tulevaisuudessa/.test(await err(`select stock_lock_inventory(public.fi_today() + 1)`) || ''));
const expectD1 = total(await vl(d1));
r = await one(`select stock_lock_inventory($1::date, 'Vuoden lopun inventaario') j`, [d1]);
const lock1 = r.j.lock_id;
check('Lukitus palauttaa summan = päivän arvo', Math.round(Number(r.j.total) * 100) / 100 === expectD1 && r.j.missing === 4, { j: r.j, expectD1 });
r = await one(`select status, lock_date::text d, item_count, missing_count, created_by, note from stock_inventory_locks where id = $1`, [lock1]);
check('Lukitus tallentui: voimassa, päivä, tekijä, huomautus', r.status === 'voimassa' && r.d === d1 && r.created_by === U && r.note === 'Vuoden lopun inventaario', r);
r = await one(`select count(*)::int n, round(sum(value), 2)::float s from stock_inventory_lock_lines where lock_id = $1`, [lock1]);
check('Lukitusrivit: määrä ja summa täsmäävät', r.n === (await vl(d1)).length && r.s === expectD1, r);
r = await one(`select item_name, code, unit, unit_price::float p from stock_inventory_lock_lines where lock_id = $1 and item_id = $2`, [lock1, I.rulla]);
check('Rivillä nimi, koodi, yksikkö ja hinta', r.item_name === 'Rullasalpa' && r.code === '4000' && r.unit === 'kpl' && r.p === 4.27, r);
check('Kirjautunut ei voi kirjoittaa lukitustauluun suoraan', /permission denied/.test(await err(`insert into stock_inventory_locks (lock_date, valuation) values (current_date, 'x')`) || ''));
check('Kirjautunut näkee lukitukset', (await q('select id from stock_inventory_locks')).length === 1);
await asAdmin();
check('Lukitusrivejä ei voi muokata (edes ylläpitäjä)', /ei voi muokata/.test(await err(`update stock_inventory_lock_lines set value = 0 where lock_id = '${lock1}'`) || ''));
check('Lukitusrivejä ei voi poistaa', /ei voi muokata tai poistaa/.test(await err(`delete from stock_inventory_lock_lines where lock_id = '${lock1}'`) || ''));
check('Lukitusta ei voi poistaa', /ei voi poistaa/.test(await err(`delete from stock_inventory_locks where id = '${lock1}'`) || ''));
check('Lukituksen summaa ei voi muuttaa', /ei voi muokata/.test(await err(`update stock_inventory_locks set total_value = 1 where id = '${lock1}'`) || ''));
await asUser(U);

// Lukittu jakso
const eL = await err(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, 1, 'saapuminen', $2)`, [I.ruuvi, d1]);
check('Kirjaus lukitulle päivälle torjutaan selkokielisellä viestillä', /Inventaario on lukittu .* asti/.test(eL || ''), eL);
check('Kirjaus lukitusta aiemmalle päivälle torjutaan', /lukittu/.test(await err(`insert into stock_movements (item_id, qty, reason, happened_on) values ($1, 1, 'saapuminen', $2)`, [I.ruuvi, d3]) || ''));
check('stock_count lukitulle päivälle torjutaan', /lukittu/.test(await err(`select stock_count($1, null, 50, null, null, null, $2::date)`, [I.ruuvi, d1]) || ''));
check('stock_receive_lot lukitulle päivälle torjutaan', /lukittu/.test(await err(`select stock_receive_lot($1, 'E5', null, $2::date, null, '[{"length_mm": 3000, "qty": 1}]'::jsonb)`, [I.n200, d2]) || ''));
check('Tämän päivän kirjaus toimii lukituksen jälkeen', !(await err(`insert into stock_movements (item_id, qty, reason) values ($1, 1, 'saapuminen')`, [I.ruuvi])));
check('Nipun siirto tänään toimii lukituksen jälkeen', !(await err(`select stock_move_lot($1, $2)`, [LOT.a, L1])));

// Uudelleenlukitus samalle päivälle
r = await one(`select stock_lock_inventory($1::date) j`, [d1]);
const lock2 = r.j.lock_id;
check('Uudelleenlukitus kertoo korvatun', r.j.replaced === lock1, r.j);
r = await q(`select id, status, replaced_by, close_reason from stock_inventory_locks order by created_at`);
check('Vanha lukitus: korvattu + viittaus uuteen', r[0].status === 'korvattu' && r[0].replaced_by === lock2 && r[0].close_reason === 'Korvattu uudella lukituksella', r);
check('Vain yksi voimassa samalle päivälle', r.filter((l) => l.status === 'voimassa').length === 1);

// Avaus
check('Avaus vaatii syyn', /syy/.test(await err(`select stock_unlock_inventory($1, 'x')`, [lock2]) || ''));
check('Korvattua lukitusta ei voi avata', /ei ole voimassa/.test(await err(`select stock_unlock_inventory($1, 'Unohtunut laatikko')`, [lock1]) || ''));
await q(`select stock_unlock_inventory($1, 'Unohtunut laatikko löytyi')`, [lock2]);
r = await one(`select status, close_reason, closed_by from stock_inventory_locks where id = $1`, [lock2]);
check('Avattu: tila, syy ja avaaja tallessa', r.status === 'avattu' && r.close_reason === 'Unohtunut laatikko löytyi' && r.closed_by === U, r);
check('Avauksen jälkeen takautuva kirjaus onnistuu', !(await err(`insert into stock_movements (item_id, qty, reason, happened_on, ref) values ($1, 10, 'saapuminen', $2, 'laatikko')`, [I.ruuvi, d1])));
r = await one(`select stock_lock_inventory($1::date) j`, [d1]);
check('Uusi lukitus sisältää korjauksen (+10 × 0,15 = +1,50 €)', Math.round((Number(r.j.total) - expectD1) * 100) / 100 === 1.5, { total: r.j.total, expectD1 });
r = await q(`select status from stock_inventory_locks order by created_at`);
check('Historia: korvattu, avattu, voimassa', r.map((l) => l.status).join(',') === 'korvattu,avattu,voimassa', r);

// Oikeudet
await asAdmin();
r = await q(`select p.proname, has_function_privilege('anon', p.oid, 'execute') a, has_function_privilege('authenticated', p.oid, 'execute') u
  from pg_proc p where p.proname in ('stock_value_lines', 'stock_lock_inventory', 'stock_unlock_inventory', 'stock_count')`);
check('RPC:t: kirjautunut saa, anon ei', r.length === 4 && r.every((f) => f.u && !f.a), r);

// 5. Peruutus palauttaa v4:n ja säilyttää saldot
const balPre = await one('select count(*)::int n, sum(qty)::int s from stock_balances');
let rbErr = null; try { await db.exec(readFileSync(join(HERE, 'varasto_migraatio_v5_peruutus.sql'), 'utf8')); } catch (e) { rbErr = e.message; }
check('Peruutus menee läpi', !rbErr, rbErr);
const balPost = await one('select count(*)::int n, sum(qty)::int s from stock_balances');
check('Peruutus säilyttää saldot', balPre.n === balPost.n && balPre.s === balPost.s, { balPre, balPost });
r = await one(`select count(*)::int n from information_schema.columns where table_name = 'stock_movements' and column_name = 'happened_on'`);
check('Peruutuksen jälkeen ei happened_on-saraketta', r.n === 0);
await asUser(U);
r = await one(`select stock_count($1, null, 2, null, 'Inventaario', null) j`, [I.rulla]);
check('Peruutuksen jälkeen v4:n stock_count toimii', r.j.before === 2 && r.j.diff === 0, r.j);
await asAdmin();
let mErr = null; try { await db.exec(MIGRATION); } catch (e) { mErr = e.message; }
check('Migraation voi ajaa uudelleen peruutuksen jälkeen', !mErr, mErr);

const ok = results.filter(([, c]) => c).length;
console.log(`\n${ok}/${results.length} OK`);
process.exit(ok === results.length ? 0 : 1);
