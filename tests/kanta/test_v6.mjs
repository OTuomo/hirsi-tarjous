// Migraatio v6:n testit PGlitellä (nimi hinnastosta). Ei koske oikeaan kantaan.
// Ajo:  cd tests/kanta && npm install && node test_v6.mjs
// Rakenne: schema_v4.sql + varasto_migraatio_v5.sql + schema_v5_kytkenta.sql (= oikean kannan tila ennen v6) + v6
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const rd = (f) => readFileSync(join(HERE, f), 'utf8');
const results = [];
const check = (name, cond, info = '') => { results.push([name, !!cond]); console.log((cond ? 'PASS ' : 'FAIL ') + name + (cond ? '' : '  ← ' + JSON.stringify(info))); };

const db = new PGlite();
const q = async (sql, params) => (await db.query(sql, params)).rows;
const one = async (sql, params) => (await q(sql, params))[0];
async function err(sql, params) { try { await db.query(sql, params); return null; } catch (e) { return e.message; } }
const asUser = (uid) => db.exec(`reset role; select set_config('request.jwt.claim.sub', '${uid}', false); set role authenticated;`);
const asAdmin = () => db.exec('reset role;');

const U = '00000000-0000-4000-8000-0000000000aa';
const id = (n) => '00000000-0000-4000-8000-' + String(n).padStart(12, '0');
const P = { pala: id(101), alusta: id(102), narvi: id(103), jere: id(104), kori: id(105), ilman: id(106) };
const I = { pala: id(201), alusta: id(202), narvi: id(203), jere: id(204), kori: id(205), korivapaa: id(206), nippu: id(207) };

for (const f of ['schema_v4.sql', 'varasto_migraatio_v5.sql', 'schema_v5_kytkenta.sql']) {
  try { await db.exec(rd(f)); } catch (e) { console.error(f + ' epäonnistui:', e.message); process.exit(1); }
}
await db.exec(`
insert into auth.users values ('${U}');
insert into product_categories (name, code_from, code_to, pricing_default, stock_mode, sort_order) values
 ('Hirret', 2000, 2999, 'cubic', 'lot_length', 10), ('Pienrauta', 4000, 4999, 'simple', 'piece', 40), ('Tarvikkeet', 5000, 5999, 'simple', 'piece', 50);
insert into products (id, code, name, unit, category, status, pricing_model, ostohinta, kpl) values
 ('${P.pala}', '5017', 'Palosuojalevy Warma Steel', 'kpl', 'Tarvikkeet', 'stock_only', 'simple', null, 1),
 ('${P.alusta}', '5060', 'Kiukaan asennusalusta', 'Kpl', 'Tarvikkeet', 'active', 'simple', 55.72, 1),
 ('${P.narvi}', '5004', 'Kiukaan asennusalusta Narvi', 'kpl', 'Tarvikkeet', 'stock_only', 'simple', null, 1),
 ('${P.jere}', '5006', 'Jeremias piippusäililö 22l RST', 'kpl', 'Tarvikkeet', 'stock_only', 'simple', null, 1),
 ('${P.kori}', '5021', 'Kivikori', 'kpl', 'Tarvikkeet', 'stock_only', 'simple', null, 1),
 ('${P.ilman}', '4000', 'Rullasalpa', 'Kpl', 'Pienrauta', 'active', 'simple', 4.27, 1);
insert into stock_items (id, name, kind, unit, product_id, width_mm, thickness_mm, created_by) values
 ('${I.korivapaa}', 'Kivikori', 'piece', 'kpl', null, null, null, '${U}'),
 ('${I.pala}', 'Palosuojalevy 480x980mm Warma Steel', 'piece', 'kpl', '${P.pala}', null, null, '${U}'),
 ('${I.alusta}', 'Kiukaan asennusalusta', 'piece', 'kpl', '${P.alusta}', null, null, '${U}'),
 ('${I.narvi}', 'Kiukaan asennusalusta Narvi', 'piece', 'kpl', '${P.narvi}', null, null, '${U}'),
 ('${I.jere}', 'Jeremias piippusäililö 22l RST', 'piece', 'kpl', '${P.jere}', null, null, '${U}'),
 ('${I.kori}', 'Kivikori (5021)', 'piece', 'kpl', '${P.kori}', null, null, '${U}'),
 ('${I.nippu}', '100x200', 'lot_length', 'kpl', null, 200, 100, '${U}');
`);
await asUser(U);
await db.exec(`insert into stock_movements (item_id, qty, reason, ref) values
 ('${I.pala}', 4, 'korjaus', 'Inventaario 12/2026'), ('${I.alusta}', 11, 'korjaus', 'Inventaario 12/2026'), ('${I.jere}', 2, 'korjaus', 'Inventaario 12/2026');`);

// ─── Ennen v6: ongelma näkyy (negatiivinen kontrolli) ─────────────────────
await db.exec(`update products set name = 'Jeremias piippusäiliö 22l RST' where id = '${P.jere}'`);
let r = await one(`select name from stock_items where id = '${I.jere}'`);
check('Ennen v6: hinnaston nimenmuutos EI siirry varastoon', r.name === 'Jeremias piippusäililö 22l RST', r);
check('Ennen v6: linkitetyn nimen voi muuttaa varastossa', (await err(`update stock_items set name = 'Kiukaan alusta' where id = '${I.alusta}'`)) === null);
await db.exec(`update stock_items set name = 'Kiukaan asennusalusta' where id = '${I.alusta}'`);
check('Ennen v6: tuplanimi uudessa nimikkeessä kaatuu (tuplasuoja)', /stock_items_name_uq/.test(await err(`select stock_create_item('Kivikori', 'Tarvikkeet')`) || ''));
const before = await one(`select count(*)::int n, sum(qty)::int s from stock_movements`);
const balBefore = await one(`select count(*)::int n, sum(qty)::int s from stock_balances`);

// ─── Migraatio v6 ─────────────────────────────────────────────────────────
await asAdmin();
try { await db.exec(rd('varasto_migraatio_v6.sql')); check('Migraatio v6 ajettu', true); } catch (e) { check('Migraatio v6 ajettu', false, e.message); process.exit(1); }

const DIFF = `select p.code, p.name pname, s.name sname from stock_items s join products p on p.id = s.product_id
               where s.name is distinct from stock_item_name_for(p.name, p.code, s.id)`;
r = await one(`select p.name pname, s.name sname from products p join stock_items s on s.product_id = p.id where p.id = '${P.pala}'`);
check('5017: hinnaston nimi = Sannan varastonimi', r.pname === 'Palosuojalevy 480x980mm Warma Steel' && r.sname === r.pname, r);
r = await one(`select name from stock_items where id = '${I.jere}'`);
check('Kertakorjaus: aiemmin eriytynyt nimi (5006) hinnaston mukaiseksi', r.name === 'Jeremias piippusäiliö 22l RST', r);
check('Kertakorjaus: eroavia nimiä 0 (ajon jälkeinen tarkistuskysely)', (await q(DIFF)).length === 0, await q(DIFF));
r = await one(`select name from stock_items where id = '${I.kori}'`);
check('Tuplanimi: koodi suluissa säilyy (Kivikori (5021))', r.name === 'Kivikori (5021)', r);
check('Kirjaukset ennallaan', JSON.stringify(await one(`select count(*)::int n, sum(qty)::int s from stock_movements`)) === JSON.stringify(before));
check('Saldot ennallaan', JSON.stringify(await one(`select count(*)::int n, sum(qty)::int s from stock_balances`)) === JSON.stringify(balBefore));

// ─── Käyttäjänä: hinnasto → varasto ───────────────────────────────────────
await asUser(U);
await db.exec(`update products set name = 'Kiukaan asennusalusta Harvia' where id = '${P.alusta}'`);
r = await one(`select name, category from stock_items where id = '${I.alusta}'`);
check('Hinnaston nimenmuutos siirtyy varastoon', r.name === 'Kiukaan asennusalusta Harvia', r);
check('Hinnaston tallennus toimii, vaikka nimi on jo toisella nimikkeellä', (await err(`update products set name = 'kivikori ' where id = '${P.alusta}'`)) === null);
r = await one(`select name from stock_items where id = '${I.alusta}'`);
check('… varastossa nimeen tuotekoodi (kivikori (5060))', r.name === 'kivikori (5060)', r);
await db.exec(`update products set code = '5061' where id = '${P.alusta}'`);
r = await one(`select name from stock_items where id = '${I.alusta}'`);
check('Tuotekoodin muutos päivittää sulkeissa olevan koodin', r.name === 'kivikori (5061)', r);
await db.exec(`update products set name = 'Kiukaan asennusalusta', code = '5060' where id = '${P.alusta}'`);
r = await one(`select name from stock_items where id = '${I.alusta}'`);
check('Yksilöllinen nimi takaisin → koodi pois', r.name === 'Kiukaan asennusalusta', r);
await db.exec(`update products set category = 'Pienrauta' where id = '${P.alusta}'`);
r = await one(`select category from stock_items where id = '${I.alusta}'`);
check('Kategorian synkronointi toimii yhä', r.category === 'Pienrauta', r);
await db.exec(`update products set category = 'Tarvikkeet' where id = '${P.alusta}'`);
check('Tyhjä nimi hinnastossa → varastonimi säilyy, ei virhettä', (await err(`update products set name = null where id = '${P.narvi}'`)) === null
  && (await one(`select name from stock_items where id = '${I.narvi}'`)).name === 'Kiukaan asennusalusta Narvi');
await db.exec(`update products set name = 'Kiukaan asennusalusta Narvi' where id = '${P.narvi}'`);
const long = 'Erittäin pitkä tuotenimi '.repeat(5);
await db.query(`update products set name = $1 where id = '${P.narvi}'`, [long]);
r = await one(`select name from stock_items where id = '${I.narvi}'`);
check('Yli 80 merkin nimi → varastossa 80 merkkiä', r.name === long.trim().slice(0, 80).trim() || r.name === long.trim().slice(0, 80), [r.name, r.name.length]);
await db.exec(`update products set name = 'Kiukaan asennusalusta Narvi' where id = '${P.narvi}'`);

// ─── Käyttäjänä: varasto ──────────────────────────────────────────────────
let e = await err(`update stock_items set name = 'Oma nimi' where id = '${I.pala}'`);
check('Varastossa linkitetyn nimeä ei voi muuttaa', e && /nimi tulee hinnastosta/.test(e), e);
check('Linkitetyn muu muokkaus (sama nimi mukana) onnistuu', (await err(`update stock_items set name = 'Palosuojalevy 480x980mm Warma Steel', unit = 'kpl' where id = '${I.pala}'`)) === null);
check('Linkitetyn kategorian suojaus toimii yhä', /kategoria tulee hinnastosta/.test(await err(`update stock_items set category = 'Pienrauta' where id = '${I.pala}'`) || ''));
check('Varaston oman nimikkeen nimen voi muuttaa', (await err(`update stock_items set name = '100x200 kuusi' where id = '${I.nippu}'`)) === null);
r = await one(`select stock_create_item('Kiuaskivet Narvi 20 kg', 'Tarvikkeet') j`);
r = await one(`select p.name pname, s.name sname from stock_items s join products p on p.id = s.product_id where s.id = $1`, [r.j.item_id]);
check('Uusi nimike inventaariosta: sama nimi hinnastossa ja varastossa', r.pname === 'Kiuaskivet Narvi 20 kg' && r.sname === r.pname, r);
const nP = (await one(`select count(*)::int n from products`)).n;
r = await err(`select stock_create_item('kivikori', 'Tarvikkeet')`);
check('Tuplasuoja säilyy: uusi nimike varastossa jo olevalla nimellä kaatuu kuten ennen', r && /stock_items_name_uq/.test(r) && (await one(`select count(*)::int n from products`)).n === nP, r);
r = await one(`select stock_create_item('Kivikori Warma', 'Tarvikkeet') j`);
check('Uusi nimike eri nimellä onnistuu', /^50[0-9][0-9]$/.test(r.j.code), r);
r = await one(`select stock_item_for_product('${P.ilman}') i`);
r = await one(`select name from stock_items where id = $1`, [r.i]);
check('stock_item_for_product: nimi hinnastosta', r.name === 'Rullasalpa', r);
r = await one(`select item_name from stock_value_lines() where code = '5017'`);
check('Varaston arvo -raportti näyttää uuden nimen', r && r.item_name === 'Palosuojalevy 480x980mm Warma Steel', r);
check('Lopuksi eroavia nimiä 0', (await q(DIFF)).length === 0, await q(DIFF));
check('anon ei voi kutsua stock_item_name_for', /permission denied/.test(await (async () => { await db.exec('reset role; set role anon;'); const m = await err(`select stock_item_name_for('a','1',null)`); await asAdmin(); return m || ''; })()));

// ─── Peruutus ja uudelleenajo ─────────────────────────────────────────────
await asAdmin();
try { await db.exec(rd('varasto_migraatio_v6_peruutus.sql')); check('Peruutus ajettu', true); } catch (x) { check('Peruutus ajettu', false, x.message); }
await asUser(U);
check('Peruutuksen jälkeen linkitetyn nimen voi taas muuttaa varastossa', (await err(`update stock_items set name = 'Palosuojalevy (vanha)' where id = '${I.pala}'`)) === null);
await db.exec(`update products set name = 'Kiukaan asennusalusta X' where id = '${P.alusta}'`);
check('Peruutuksen jälkeen nimi ei synkronoidu', (await one(`select name from stock_items where id = '${I.alusta}'`)).name === 'Kiukaan asennusalusta');
await db.exec(`update products set category = 'Pienrauta' where id = '${P.alusta}'`);
check('Peruutuksen jälkeen kategoria synkronoituu yhä', (await one(`select category from stock_items where id = '${I.alusta}'`)).category === 'Pienrauta');
await asAdmin();
check('stock_item_name_for poistettu', (await one(`select count(*)::int n from pg_proc where proname = 'stock_item_name_for'`)).n === 0);
try { await db.exec(rd('varasto_migraatio_v6.sql')); check('v6 uudelleen peruutuksen jälkeen', true); } catch (x) { check('v6 uudelleen peruutuksen jälkeen', false, x.message); }
check('Uudelleenajon jälkeen eroavia nimiä 0', (await q(DIFF)).length === 0, await q(DIFF));

const ok = results.filter(([, k]) => k).length;
console.log(`\n${ok}/${results.length} OK`);
process.exit(ok === results.length ? 0 : 1);
