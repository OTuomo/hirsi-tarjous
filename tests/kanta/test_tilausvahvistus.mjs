// Tilausvahvistus-migraation testit PGlitellä. Ei koske oikeaan kantaan.  Ajo: npm install && node test_tilausvahvistus.mjs
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const HERE = dirname(fileURLToPath(import.meta.url));
const rd = f => readFileSync(join(HERE, f), 'utf8');
const results = [];
const check = (n, c, info = '') => { results.push(!!c); console.log((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  ← ' + JSON.stringify(info))); };
const db = new PGlite();
const one = async (s, p) => (await db.query(s, p)).rows[0];
const err = async (s, p) => { try { await db.query(s, p); return null; } catch (e) { return e.message; } };
// Kuten PostgREST: JSON-runko → vain rungossa olevat sarakkeet
const cols = o => Object.keys(o).map(k => `"${k}"`).join(',');
const post = async o => one(`insert into quotes (${cols(o)}) select ${cols(o)} from json_populate_record(null::quotes, $1::json) returning *, order_confirmed_on::text d`, [JSON.stringify(o)]);
const patch = async (id, o) => one(`update quotes q set (${cols(o)}) = row(${Object.keys(o).map(k => `b."${k}"`).join(',')}) from json_populate_record(null::quotes, $1::json) b where q.id = $2 returning q.*, q.order_confirmed_on::text d`, [JSON.stringify(o), id]);
const perr = async f => { try { await f(); return null; } catch (e) { return e.message; } };

await db.exec(rd('schema_quotes.sql'));
await db.exec(`insert into quotes (quote_number, status, sale_type, is_template, internal_note, total_gross) values
 ('V-1','ORDERED','tarjous',false,'vanha huomio',100.10),('V-2','COMPLETED','tarjous',false,null,200),('V-3','QUOTED','tarjous',false,null,300),
 ('V-4','COMPLETED','myymala',false,null,5),(null,'DRAFT','tarjous',true,null,1000),('V-6','ARCHIVED','tarjous',false,null,7)`);
const snap = async () => JSON.stringify((await db.query(`select to_jsonb(q) - 'agreed_items' - 'order_confirmed_on' j from quotes q order by id`)).rows);
const before = await snap();

check('Ennen migraatiota: agreed_items-tallennus kaatuu (siksi kanta ennen sivua)', /agreed_items/.test(await perr(() => post({ status: 'DRAFT', agreed_items: [] })) || ''));
await db.exec(rd('tilausvahvistus_migraatio.sql'));
check('Vanhat rivit täsmälleen ennallaan', await snap() === before);
check('Vanhoille riveille ei tule päivää eikä listaa', (await one(`select count(*)::int n from quotes where agreed_items is not null or order_confirmed_on is not null`)).n === 0);
await db.exec(rd('tilausvahvistus_migraatio.sql'));
check('Migraation voi ajaa kahdesti', await snap() === before && (await one(`select count(*)::int n from pg_trigger where tgname='quotes_order_confirmed_on_trg'`)).n === 1);

await db.exec('set role authenticated');
const today = (await one(`select (now() at time zone 'Europe/Helsinki')::date::text d`)).d;
const items = [{ h: 'Toimitukseen kuuluu', out: false, rows: ['Pintakäsittely "yhteen" kertaan', '<b>ä & ö</b>'] }, { h: 'Ei kuulu', out: true, rows: [] }];

let r = await post({ status: 'DRAFT', agreed_items: items, quote_number: 'T-1' });
check('Lista tallentuu ja palautuu samana', JSON.stringify(r.agreed_items.map(g => [g.h, g.out, g.rows])) === JSON.stringify(items.map(g => [g.h, g.out, g.rows])), r.agreed_items);
check('Luonnokselle ei päivää', r.d === null);
r = await patch(r.id, { status: 'QUOTED' }); check('Tarjotulle ei päivää', r.d === null);
r = await patch(r.id, { status: 'ORDERED', status_changed_at: new Date().toISOString() }); check('Tilatuksi → päivä = tänään (Suomen aika)', r.d === today, r.d);
check('Tilanvaihto ei koske listaan', r.agreed_items.length === 2);
r = await patch(r.id, { order_confirmed_on: '2026-12-01', status: 'ORDERED' }); check('Päivän voi muuttaa käsin', r.d === '2026-12-01');
r = await patch(r.id, { status: 'COMPLETED' }); check('Valmiiksi ei muuta päivää', r.d === '2026-12-01');
r = await patch(r.id, { status: 'QUOTED' }); r = await patch(r.id, { status: 'ORDERED' }); check('Takaisin ja uudelleen Tilatuksi: ensimmäinen päivä säilyy', r.d === '2026-12-01');
r = await patch(r.id, { status: 'ORDERED', notes: 'x' }); check('Tavallinen tallennus (status mukana) ei muuta päivää', r.d === '2026-12-01');
r = await patch(r.id, { order_confirmed_on: null, status: 'ORDERED' }); check('Tyhjennetty päivä pysyy tyhjänä', r.d === null);
r = await patch(r.id, { notes: 'y', status: 'ORDERED' }); check('…myös seuraavassa tallennuksessa', r.d === null);
r = await patch(r.id, { agreed_items: null }); check('JSON null → SQL null', (await one('select agreed_items is null t from quotes where id=$1', [r.id])).t);
r = await post({ status: 'ORDERED' }); check('Uusi tarjous suoraan Tilattuna saa päivän', r.d === today);
r = await post({ status: 'QUOTED' }); r = await patch(r.id, { status: 'COMPLETED' }); check('Tarjottu → Valmis suoraan saa päivän', r.d === today);
r = await post({ status: 'COMPLETED', sale_type: 'myymala' }); check('Myymälän kassamyynti ei saa päivää', r.d === null);
r = await post({ status: 'DRAFT', is_template: true, template_name: 'Malli' }); check('Malli ei saa päivää', r.d === null);
r = await one(`update quotes set status='COMPLETED' where quote_number='V-1' returning order_confirmed_on::text d`); check('Vanha tilaus → Valmis ei saa väärää päivää', r.d === null);
check('Objekti listan tilalla estetään', /quotes_agreed_items_check/.test(await perr(() => post({ status: 'DRAFT', agreed_items: { h: 'x' } })) || ''));
check('Merkkijono listan tilalla estetään', /quotes_agreed_items_check/.test(await perr(() => post({ status: 'DRAFT', agreed_items: 'teksti' })) || ''));
check('Tyhjä lista kelpaa', Array.isArray((await post({ status: 'DRAFT', agreed_items: [] })).agreed_items));
await db.exec('reset role; set role anon');
check('Kirjautumaton ei näe rivejä', (await one('select count(*)::int n from quotes')).n === 0);
check('Kirjautumaton ei voi lisätä', /row-level security/.test(await err(`insert into quotes (status) values ('ORDERED')`) || ''));
await db.exec('reset role');

await db.exec(`delete from quotes where coalesce(quote_number,'') not like 'V-%' and not (is_template and total_gross = 1000); update quotes set status='ORDERED' where quote_number='V-1'`);
await db.exec(rd('tilausvahvistus_peruutus.sql'));
check('Peruutus poistaa sarakkeet, triggerin ja funktion', (await one(`select (select count(*) from information_schema.columns where table_name='quotes' and column_name in ('agreed_items','order_confirmed_on'))::int + (select count(*) from pg_trigger where tgname like 'quotes_order%')::int + (select count(*) from pg_proc where proname='quotes_order_confirmed_on')::int n`)).n === 0);
check('Peruutuksen jälkeen vanhat rivit ennallaan', await snap() === before);
const ok = results.filter(Boolean).length; console.log(`\n${ok}/${results.length} OK`); process.exit(ok === results.length ? 0 : 1);
