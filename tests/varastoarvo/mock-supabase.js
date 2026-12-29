// Mock-Supabase print_varastoarvo.html:n testeihin (11.12.2026, migraatio v5).
// stock_value_lines palauttaa kiinteän datan, joka on tuotettu oikealla SQL-funktiolla (tests/kanta/test_v5.mjs --write-fixture).
// Lukitus ja avaus jäljittelevät kannan RPC:itä muistissa. Ennen latausta voi asettaa:
//   window.__FIXTURE = [...]          (kiinteä data, testi syöttää value_lines_fixture.json:n)
//   window.__BYDAY = { 'vvvv-kk-pp': [...] }  (eri data tietylle päivälle)
//   window.__LOCKS = [...], window.__LOCK_LINES = [...]   (valmiit lukitukset)
//   window.__PREFAIL = { taulu_tai_rpc: true }
(function () {
  const uuid = () => 'xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx'.replace(/x/g, () => (Math.random() * 16 | 0).toString(16));
  const DB = window.__DB = {
    product_categories: [
      { name: 'Hirret', sort_order: 10 }, { name: 'Höylätty', sort_order: 30 }, { name: 'Pienrauta', sort_order: 40 },
      { name: 'Tarvikkeet', sort_order: 50 }, { name: 'Kattotarvikkeet', sort_order: 70 }
    ],
    // tarkistuslista (29.12.2026): testit antavat rivit window.__TABLES:ssa
    stock_items: [], stock_balances: [], products: [], stock_lots: [],
    stock_inventory_locks: (window.__LOCKS || []).map((x) => Object.assign({}, x)),
    stock_inventory_lock_lines: (window.__LOCK_LINES || []).map((x) => Object.assign({}, x))
  };
  Object.assign(DB, window.__TABLES || {});
  // Tila säilyy sivulatausten yli (lukitus → siirrytään ?lukitus=… -osoitteeseen)
  try { const saved = JSON.parse(sessionStorage.getItem('__mockdb') || 'null'); if (saved) { DB.stock_inventory_locks = saved.locks; DB.stock_inventory_lock_lines = saved.lines; } } catch (e) { /* ei tallennusta */ }
  const persist = () => { try { sessionStorage.setItem('__mockdb', JSON.stringify({ locks: DB.stock_inventory_locks, lines: DB.stock_inventory_lock_lines })); } catch (e) { /* ei tallennusta */ } };
  window.__LOG = [];
  window.__FAIL = Object.assign({}, window.__PREFAIL || {});
  const err = (code, message) => ({ data: null, error: { code, message } });
  const today = () => { const d = new Date(); const p = (n) => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
  const linesFor = (day) => ((window.__BYDAY || {})[day] || window.__FIXTURE || []).map((x) => Object.assign({}, x));
  function exec(st) {
    window.__LOG.push({ table: st.table, op: st.op, filters: st.eqs });
    if (st.op !== 'select') return err('42501', 'permission denied for table ' + st.table);
    if (window.__FAIL[st.table]) return err('42P01', 'relation does not exist');
    const T = DB[st.table]; if (!T) return err('42P01', 'no table ' + st.table);
    let d = T.filter((r) => st.eqs.every(([c, v]) => (r[c] === undefined ? null : r[c]) === v)).map((r) => Object.assign({}, r));
    if (st.table === 'stock_inventory_locks') d.sort((a, b) => (b.lock_date + b.created_at).localeCompare(a.lock_date + a.created_at));
    if (st.table === 'stock_inventory_lock_lines') d.sort((a, b) => a.line_no - b.line_no);
    if (st.limit) d = d.slice(0, st.limit);
    return { data: d, error: null };
  }
  function from(table) {
    const st = { table, op: 'select', eqs: [], limit: null };
    const b = {
      select() { return b; }, order() { return b; }, range() { return b; }, limit(n) { st.limit = n; return b; },
      eq(c, v) { st.eqs.push([c, v]); return b; },
      is(c, v) { st.eqs.push([c, v]); return b; },
      insert() { st.op = 'insert'; return b; }, update() { st.op = 'update'; return b; }, delete() { st.op = 'delete'; return b; },
      then(res, rej) { return new Promise((r) => setTimeout(r, 5)).then(() => exec(st)).then(res, rej); }
    };
    return b;
  }
  async function rpc(name, args) {
    window.__LOG.push({ rpc: name, args: JSON.parse(JSON.stringify(args || {})) });
    await new Promise((r) => setTimeout(r, 10));
    if (window.__FAIL[name]) return err('PGRST202', 'Could not find the function public.' + name);
    if (name === 'stock_value_lines') {
      if (args.p_date && args.p_date > today()) return err('22023', 'Päivä ei voi olla tulevaisuudessa');
      return { data: linesFor(args.p_date || today()), error: null };
    }
    if (name === 'stock_lock_inventory') {
      if (!args.p_date || args.p_date > today()) return err('22023', 'Valitse lukittava päivä (ei tulevaisuudessa)');
      const lines = linesFor(args.p_date);
      const id = uuid(), now = new Date().toISOString();
      const old = DB.stock_inventory_locks.find((l) => l.lock_date === args.p_date && l.status === 'voimassa');
      if (old) Object.assign(old, { status: 'korvattu', closed_at: now, close_reason: 'Korvattu uudella lukituksella', replaced_by: id });
      const total = lines.reduce((s, x) => s + (x.value || 0), 0);
      DB.stock_inventory_locks.push({ id, lock_date: args.p_date, status: 'voimassa', total_value: total, item_count: lines.length,
        missing_count: lines.filter((x) => x.missing_reason).length, valuation: 'Viimeisin ostohinta (hinnasto ja varaston nimikkeet lukitushetkellä), alv 0 %',
        note: args.p_note || null, created_at: now, closed_at: null, close_reason: null, replaced_by: null });
      lines.forEach((x, i) => { const { fix, candidates, ...rest } = x; DB.stock_inventory_lock_lines.push(Object.assign({ lock_id: id, line_no: i + 1 }, rest)); });
      persist();
      return { data: { lock_id: id, total, items: lines.length, missing: lines.filter((x) => x.missing_reason).length, replaced: old ? old.id : null }, error: null };
    }
    if (name === 'stock_unlock_inventory') {
      const l = DB.stock_inventory_locks.find((x) => x.id === args.p_lock_id);
      if (!l) return err('23514', 'Lukitusta ei löydy');
      if (l.status !== 'voimassa') return err('23514', 'Lukitus ei ole voimassa');
      if (!args.p_reason || args.p_reason.trim().length < 3) return err('22023', 'Kirjoita syy lukituksen avaamiselle (3–500 merkkiä)');
      Object.assign(l, { status: 'avattu', closed_at: new Date().toISOString(), close_reason: args.p_reason.trim() });
      persist();
      return { data: null, error: null };
    }
    return err('42883', 'no function ' + name);
  }
  window.supabase = { createClient: () => ({ from, rpc, auth: { signOut: async () => ({}), getSession: async () => ({ data: { session: {} } }) } }) };
})();
