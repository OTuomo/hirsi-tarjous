// Mock-Supabase hinnasto.html:n testeihin: muistinvarainen kanta + kirjausloki
(function () {
  const uuid = () => 'xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx'.replace(/x/g, () => (Math.random() * 16 | 0).toString(16));
  const L1 = '11111111-1111-4111-8111-111111111111', L2 = '22222222-2222-4222-8222-222222222222', L3 = '33333333-3333-4333-8333-333333333333';
  const P = {
    rulla: 'aaaaaaaa-0000-4000-8000-000000000001', vasta: 'aaaaaaaa-0000-4000-8000-000000000002', ruuvi: 'aaaaaaaa-0000-4000-8000-000000000003',
    hirsi: 'aaaaaaaa-0000-4000-8000-000000000004', tyo: 'aaaaaaaa-0000-4000-8000-000000000005', pelti: 'aaaaaaaa-0000-4000-8000-000000000006',
    pala: 'aaaaaaaa-0000-4000-8000-000000000007'
  };
  const I = { rulla: 'bbbbbbbb-0000-4000-8000-000000000001', vasta: 'bbbbbbbb-0000-4000-8000-000000000002', pelti: 'bbbbbbbb-0000-4000-8000-000000000006' };
  const prod = (id, code, name, category, unit, extra) => Object.assign({ id, code, name, category, unit, price: 1, vat_percent: 25.5, status: 'active', active: true, pricing_model: 'simple', ostohinta: 1, kate_percent: 0, kpl: 1, varasto_maara: null, varasto_alaraja: null, supplier_code: null, barcode: null }, extra || {});
  const DB = window.__DB = {
    product_categories: [
      { id: 'c1', name: 'Hirret', code_from: 2000, code_to: 2999, pricing_default: 'cubic', stock_mode: 'lot_length', sort_order: 0, active: true },
      { id: 'c2', name: 'Pienrauta', code_from: 4000, code_to: 4999, pricing_default: 'simple', stock_mode: 'piece', sort_order: 1, active: true },
      { id: 'c3', name: 'Kattotarvikkeet', code_from: 7000, code_to: 7999, pricing_default: 'simple', stock_mode: 'piece', sort_order: 2, active: true },
      { id: 'c4', name: 'Työ', code_from: 0, code_to: 99, pricing_default: 'simple', stock_mode: 'none', sort_order: 3, active: true }
    ],
    products: [
      prod(P.rulla, '4000', 'Rullasalpa', 'Pienrauta', 'Kpl', { supplier_code: 'ABC-123', barcode: '6412345678901' }),
      prod(P.vasta, '4002', 'Vastarauta, Huullettu ovi', 'Pienrauta', 'Kpl', { varasto_alaraja: 5 }),
      prod(P.ruuvi, '4003', 'Ruuvi 5x50', 'Pienrauta', 'Kpl', { varasto_alaraja: 2, status: 'stock_only' }),
      prod(P.hirsi, '2000', 'Hirsi 200x200', 'Hirret', 'jm', { pricing_model: 'cubic', varasto_alaraja: 10 }),
      prod(P.tyo, '10', 'Asennustyö', 'Työ', 'h'),
      prod(P.pelti, '7000', 'Räystäspelti', 'Kattotarvikkeet', 'jm', { varasto_alaraja: 8 }),
      // Sannan 11.12. tapaus: varastosta luotu tuote ilman ostohintaa (hinta 0)
      prod(P.pala, '5017', 'Palosuojalevy Warma Steel', 'Pienrauta', 'kpl', { status: 'stock_only', price: 0, ostohinta: null })
    ],
    stock_items: [
      { id: I.rulla, product_id: P.rulla, name: 'Rullasalpa', kind: 'piece', unit: 'kpl', active: true },
      { id: I.vasta, product_id: P.vasta, name: 'Vastarauta, Huullettu ovi', kind: 'piece', unit: 'kpl', active: true },
      { id: I.pelti, product_id: P.pelti, name: 'Räystäspelti', kind: 'length_piece', unit: 'kpl', active: true },
      { id: 'bbbbbbbb-0000-4000-8000-0000000000ff', product_id: null, name: '100x200', kind: 'lot_length', unit: 'kpl', active: true }
    ],
    stock_locations: [{ id: L1, name: 'Hylly 1', active: true }, { id: L2, name: 'Hylly 10', active: true }, { id: L3, name: 'Vanha halli', active: false }],
    product_components: [],
    quotes: [], // tuotteen käyttötarkistus (sections_json ilike)
    stock_movements: [
      { id: uuid(), item_id: I.rulla, location_id: L1, length_mm: null, qty: 12, reason: 'korjaus' },
      { id: uuid(), item_id: I.rulla, location_id: null, length_mm: null, qty: 3, reason: 'korjaus' },
      { id: uuid(), item_id: I.pelti, location_id: L1, length_mm: 2500, qty: 3, reason: 'korjaus' }
    ]
  };
  window.__IDS = { P, I, L1, L2, L3 };
  window.__LOG = [];
  window.__FAIL = {}; // esim. { stock_product_balances: true }
  window.__FAILERR = {}; // pakotettu kantavirhe tauluun, esim. { products: { code: '23502', message: '…' } }
  const sameLoc = (a, b) => (a || null) === (b || null);
  function balance(itemId, loc, len) { return DB.stock_movements.filter(m => m.item_id === itemId && sameLoc(m.location_id, loc) && (m.length_mm || null) === (len || null)).reduce((s, m) => s + m.qty, 0); }
  function viewBalances() {
    const out = new Map();
    for (const m of DB.stock_movements) {
      const it = DB.stock_items.find(i => i.id === m.item_id); if (!it || !it.product_id) continue;
      const key = it.product_id;
      if (!out.has(key)) out.set(key, { product_id: it.product_id, item_id: it.id, kind: it.kind, unit: it.unit, lines: new Map() });
      const k2 = (m.location_id || '') + '|' + (m.length_mm || '');
      const o = out.get(key).lines; o.set(k2, (o.get(k2) || { loc: m.location_id, len: m.length_mm, q: 0 })); o.get(k2).q += m.qty;
    }
    const rows = [];
    for (const r of out.values()) {
      const byLoc = new Map(); let qty = 0, jm = 0;
      for (const l of r.lines.values()) { if (l.q <= 0) continue; const x = byLoc.get(l.loc || '') || { location_id: l.loc || null, location_name: l.loc ? DB.stock_locations.find(s => s.id === l.loc).name : null, qty: 0, jm: 0 }; x.qty += l.q; x.jm += l.len ? l.q * l.len / 1000 : 0; byLoc.set(l.loc || '', x); qty += l.q; jm += l.len ? l.q * l.len / 1000 : 0; }
      if (qty > 0) rows.push({ product_id: r.product_id, item_id: r.item_id, kind: r.kind, unit: r.unit, qty_now: qty, jm_now: jm, m3_now: 0, locations: [...byLoc.values()] });
    }
    return rows;
  }
  const err = (code, message) => ({ data: null, error: { code, message } });
  function exec(st) {
    window.__LOG.push({ table: st.table, op: st.op, payload: JSON.parse(JSON.stringify(st.payload || null)) });
    if (window.__FAIL[st.table]) return err('42P01', 'relation does not exist');
    if (window.__FAILERR && window.__FAILERR[st.table]) return { data: null, error: window.__FAILERR[st.table] };
    // vain tietty toiminto: 'products:delete'; { empty: true } = hiljainen RLS (ei virhettä, ei rivejä)
    const fo = window.__FAILERR && window.__FAILERR[st.table + ':' + st.op];
    if (fo) return fo.empty ? { data: [], error: null } : { data: null, error: fo };
    // products.price on kannassa NOT NULL (oletus 0): puuttuva avain → 0, eksplisiittinen null → virhe
    if (st.table === 'products' && (st.op === 'insert' || st.op === 'update')) {
      for (const r of (st.op === 'insert' ? st.payload : [st.payload])) {
        if ('price' in r && r.price === null) return err('23502', 'null value in column "price" of relation "products" violates not-null constraint');
        if (st.op === 'insert' && !('price' in r)) r.price = 0;
      }
    }
    if (st.table === 'stock_product_balances') return { data: viewBalances().filter(r => st.filters.every(f => f(r))), error: null };
    const T = DB[st.table]; if (!T) return err('42P01', 'no table ' + st.table);
    const match = r => st.filters.every(f => f(r));
    if (st.op === 'select' && st.head) return { data: null, count: T.filter(match).length, error: null };
    if (st.op === 'select') { const d = T.filter(match).map(r => Object.assign({}, r)); return { data: st.single ? d[0] : d, error: null }; }
    if (st.op === 'insert') {
      const rows = st.payload.map(r => Object.assign({ id: uuid() }, r));
      if (st.table === 'products') for (const r of rows) if (r.barcode && T.some(x => x.barcode === r.barcode)) return err('23505', 'duplicate key value violates unique constraint "products_barcode_unique"');
      if (st.table === 'stock_locations') for (const r of rows) { if (T.some(x => x.name.toLowerCase() === r.name.toLowerCase())) return err('23505', 'duplicate key value violates unique constraint "stock_locations_name_uq"'); r.active = true; }
      if (st.table === 'stock_movements') for (const r of rows) {
        if (r.location_id && !DB.stock_locations.find(l => l.id === r.location_id).active && r.qty > 0) return err('23514', 'Paikka on poistettu käytöstä');
        if (balance(r.item_id, r.location_id, r.length_mm) + r.qty < 0) return err('23514', 'new row violates check constraint "stock_balances_qty_nonneg"');
      }
      T.push(...rows);
      return { data: st.sel ? (st.single ? rows[0] : rows) : null, error: null };
    }
    if (st.op === 'update') {
      const rows = T.filter(match);
      if (st.table === 'products' && st.payload.barcode && T.some(x => x.barcode === st.payload.barcode && !rows.includes(x))) return err('23505', 'duplicate key value violates unique constraint "products_barcode_unique"');
      if (st.table === 'stock_locations' && st.payload.name && T.some(x => !rows.includes(x) && x.name.toLowerCase() === st.payload.name.toLowerCase())) return err('23505', 'duplicate key value violates unique constraint "stock_locations_name_uq"');
      rows.forEach(r => Object.assign(r, st.payload)); return { data: st.sel ? rows.map(r => Object.assign({}, r)) : null, error: null };
    }
    if (st.op === 'delete') {
      const gone = T.filter(match), keep = T.filter(r => !match(r));
      // kannan viiteavain: varastonimikkeellistä tuotetta ei voi poistaa
      if (st.table === 'products' && gone.some(p => DB.stock_items.some(i => i.product_id === p.id))) return err('23503', 'update or delete on table "products" violates foreign key constraint "stock_items_product_id_fkey" on table "stock_items"');
      T.length = 0; T.push(...keep); return { data: st.sel ? gone : null, error: null };
    }
  }
  function from(table) {
    const st = { table, op: 'select', filters: [], payload: null, single: false, sel: false };
    const b = {
      select(c, o) { if (st.op !== 'select') st.sel = true; else if (o && o.head) st.head = true; return b; },
      ilike(c, v) { const q = v.replace(/%/g, '').toLowerCase(); st.filters.push(r => String(r[c] ?? '').toLowerCase().includes(q)); return b; }, order() { return b; }, limit() { return b; }, range() { return b; },
      not(c) { st.filters.push(r => r[c] !== null && r[c] !== undefined); return b; },
      eq(c, v) { st.filters.push(r => r[c] === v); return b; }, single() { st.single = true; return b; },
      insert(rows) { st.op = 'insert'; st.payload = Array.isArray(rows) ? rows : [rows]; return b; },
      upsert(rows) { st.op = 'insert'; st.upsert = true; st.payload = Array.isArray(rows) ? rows : [rows]; return b; }, // CSV-tuonti: uudet koodit lisätään
      update(p) { st.op = 'update'; st.payload = p; return b; }, delete() { st.op = 'delete'; return b; },
      then(res, rej) { return new Promise(r => setTimeout(r, 5)).then(() => exec(st)).then(res, rej); }
    };
    return b;
  }
  async function rpc(name, args) {
    window.__LOG.push({ rpc: name, args: JSON.parse(JSON.stringify(args)) });
    await new Promise(r => setTimeout(r, 20));
    if (name === 'stock_item_for_product') {
      const ex = DB.stock_items.find(i => i.product_id === args.p_product_id); if (ex) return { data: ex.id, error: null };
      const p = DB.products.find(x => x.id === args.p_product_id);
      const it = { id: uuid(), product_id: p.id, name: p.name, kind: args.p_kind || 'piece', unit: (p.unit || 'kpl').slice(0, 10), active: true };
      DB.stock_items.push(it); return { data: it.id, error: null };
    }
    if (name === 'stock_count') {
      const before = balance(args.p_item_id, args.p_location_id, args.p_length_mm || null);
      const diff = args.p_counted_qty - before;
      if (diff) DB.stock_movements.push({ id: uuid(), item_id: args.p_item_id, location_id: args.p_location_id, length_mm: args.p_length_mm || null, qty: diff, reason: 'korjaus', ref: args.p_ref });
      return { data: { before, counted: args.p_counted_qty, diff }, error: null };
    }
    return err('42883', 'no function');
  }
  window.supabase = { createClient: () => ({ from, rpc, auth: { signOut: async () => ({}), getSession: async () => ({ data: { session: {} } }) } }) };
})();
