// Mock-Supabase varasto.html:n testeihin (11.12.2026): muistinvarainen kanta, näkymät valmiiksi laskettuina.
// Testaa kirjausten tapahtumapäivää (migraatio v5): mitä sivu lähettää kantaan (__LOG).
(function () {
  const uuid = () => 'xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx'.replace(/x/g, () => (Math.random() * 16 | 0).toString(16));
  const L1 = '11111111-1111-4111-8111-111111111111';
  const L2 = '22222222-2222-4222-8222-222222222222';
  const P = { rulla: 'aaaaaaaa-0000-4000-8000-000000000001', pelti: 'aaaaaaaa-0000-4000-8000-000000000006' };
  const I = { rulla: 'bbbbbbbb-0000-4000-8000-000000000001', pelti: 'bbbbbbbb-0000-4000-8000-000000000006', n200: 'bbbbbbbb-0000-4000-8000-0000000000ff' };
  const LOT = 'cccccccc-0000-4000-8000-000000000001';
  const DB = window.__DB = {
    product_categories: [
      { id: 'c1', name: 'Hirret', sort_order: 10, stock_mode: 'lot_length', active: true },
      { id: 'c2', name: 'Pienrauta', sort_order: 40, stock_mode: 'piece', active: true },
      { id: 'c3', name: 'Kattotarvikkeet', sort_order: 70, stock_mode: 'length_piece', active: true }
    ],
    products: [
      { id: P.rulla, code: '4000', name: 'Rullasalpa', unit: 'Kpl', category: 'Pienrauta', active: true, status: 'active', pricing_model: 'simple', supplier_code: null, barcode: null, vat_percent: 25.5 },
      { id: P.pelti, code: '7000', name: 'Räystäspelti', unit: 'jm', category: 'Kattotarvikkeet', active: true, status: 'active', pricing_model: 'simple', supplier_code: null, barcode: null, vat_percent: 25.5 }
    ],
    stock_items: [
      { id: I.rulla, name: 'Rullasalpa', kind: 'piece', unit: 'Kpl', product_id: P.rulla, category: 'Pienrauta', active: true, width_mm: null, thickness_mm: null, unit_cost: null, supplier_code: null },
      { id: I.pelti, name: 'Räystäspelti', kind: 'length_piece', unit: 'kpl', product_id: P.pelti, category: 'Kattotarvikkeet', active: true, width_mm: null, thickness_mm: null, unit_cost: null, supplier_code: null },
      { id: I.n200, name: '100x200', kind: 'lot_length', unit: 'kpl', product_id: null, category: null, active: true, width_mm: 200, thickness_mm: 100, unit_cost: 300, supplier_code: null }
    ],
    stock_grades: [],
    stock_locations: [{ id: L1, name: 'Hylly 1', sort_order: 0, active: true }, { id: L2, name: 'Vanha halli', sort_order: 0, active: false }],
    stock_lots: [{ id: LOT, location_id: null, deleted_at: null }],
    stock_lots_summary: [{ lot_id: LOT, item_id: I.n200, item_name: '100x200', package_no: 'A1', grade_id: null, grade_code: null, grade_name: null, arrived_on: '2026-11-20', note: null, length_count: 1, pcs_now: 10, jm_now: 60, m3_now: 1.2 }],
    stock_lot_lines: [{ lot_id: LOT, item_id: I.n200, item_name: '100x200', package_no: 'A1', grade_id: null, grade_code: null, grade_name: null, arrived_on: '2026-11-20', note: null, length_mm: 6000, qty_start: 10, qty_now: 10, jm_now: 60, m3_now: 1.2, m3_per_jm: 0.02 }],
    stock_piece_balances: [{ item_id: I.rulla, item_name: 'Rullasalpa', unit: 'Kpl', qty_now: 15 }],
    stock_length_balances: [{ item_id: I.pelti, item_name: 'Räystäspelti', length_mm: 2500, qty_now: 3, jm_now: 7.5 }],
    stock_balance_lines: [
      { item_id: I.rulla, lot_id: null, length_mm: null, location_id: L1, qty: 12 },
      { item_id: I.rulla, lot_id: null, length_mm: null, location_id: null, qty: 3 },
      { item_id: I.pelti, lot_id: null, length_mm: 2500, location_id: L1, qty: 3 }
    ],
    stock_movements: [{ id: uuid(), item_id: I.n200, lot_id: LOT, length_mm: 6000, location_id: null, qty: 10, reason: 'saapuminen', ref: null, created_at: '2026-12-11T10:00:00Z', happened_on: '2026-11-20' }]
  };
  window.__IDS = { P, I, LOT, L1, L2 };
  window.__LOG = [];
  const err = (code, message) => ({ data: null, error: { code, message } });
  function exec(st) {
    window.__LOG.push({ table: st.table, op: st.op, payload: st.payload ? JSON.parse(JSON.stringify(st.payload)) : null });
    // __FAIL['taulu.op'] = 'error' (virhe) | 'empty' (RLS: hiljainen tyhjä vastaus)
    const fm = (window.__FAIL || {})[st.table + '.' + st.op];
    if (fm) return fm === 'empty' ? { data: [], error: null } : err('42501', 'permission denied');
    // stock_balances: saldorivit + erikseen annetut nollarivit (__DB.stock_zero)
    const T = st.table === 'stock_balances' ? DB.stock_balance_lines.concat(DB.stock_zero || []) : DB[st.table];
    if (!T) return err('42P01', 'no table ' + st.table);
    if (st.op === 'select') { let d = T.filter((r) => st.f.every((f) => f(r))).map((r) => Object.assign({}, r)); if (st.lim) d = d.slice(0, st.lim); return { data: d, error: null }; }
    if (st.op === 'insert') { const rows = st.payload.map((r) => Object.assign({ id: uuid(), created_at: new Date().toISOString() }, st.table === 'stock_locations' ? { active: true } : null, r)); T.push(...rows); return { data: st.sel ? rows : null, error: null }; }
    if (st.op === 'update' && st.table === 'stock_items') { // migraatio v6: linkitetyn nimi tulee hinnastosta
      const rows = T.filter((r) => st.f.every((f) => f(r)));
      for (const r of rows) if (r.product_id && 'name' in st.payload && st.payload.name !== r.name) return err('23514', 'Hinnastoon linkitetyn nimikkeen nimi tulee hinnastosta');
      rows.forEach((r) => Object.assign(r, st.payload)); return { data: st.sel ? rows.map((r) => Object.assign({}, r)) : null, error: null };
    }
    if (st.op === 'update' && st.table === 'stock_locations') { // uniikki nimi kirjainkoosta riippumatta (stock_locations_name_uq)
      if (window.__FAILERR) return { data: null, error: window.__FAILERR };
      const rows = T.filter((r) => st.f.every((f) => f(r)));
      const key = (x) => x.trim().toLowerCase();
      if ('name' in st.payload && T.some((x) => !rows.includes(x) && key(x.name) === key(st.payload.name))) return err('23505', 'duplicate key value violates unique constraint "stock_locations_name_uq"');
      rows.forEach((r) => Object.assign(r, st.payload)); return { data: st.sel ? rows.map((r) => Object.assign({}, r)) : null, error: null };
    }
    if (st.op === 'update' && st.table === 'products') { const rows = T.filter((r) => st.f.every((f) => f(r))); rows.forEach((r) => Object.assign(r, st.payload)); return { data: st.sel ? rows.map((r) => Object.assign({}, r)) : null, error: null }; }
    return err('42501', 'mock: ei tuettu');
  }
  function from(table) {
    const st = { table, op: 'select', f: [], payload: null, sel: false, lim: null };
    const b = {
      select() { if (st.op !== 'select') st.sel = true; return b; }, order() { return b; }, range() { return b; },
      limit(n) { st.lim = n; return b; },
      eq(c, v) { st.f.push((r) => r[c] === v); return b; }, gt(c, v) { st.f.push((r) => r[c] > v); return b; },
      is(c, v) { st.f.push((r) => (r[c] === undefined ? null : r[c]) === v); return b; },
      not(c, op, v) { st.f.push((r) => r[c] !== null && r[c] !== undefined); return b; },
      insert(rows) { st.op = 'insert'; st.payload = Array.isArray(rows) ? rows : [rows]; return b; },
      update(p) { st.op = 'update'; st.payload = p; return b; }, delete() { st.op = 'delete'; return b; },
      then(res, rej) { return new Promise((r) => setTimeout(r, 5)).then(() => exec(st)).then(res, rej); }
    };
    return b;
  }
  async function rpc(name, args) {
    window.__LOG.push({ rpc: name, args: JSON.parse(JSON.stringify(args || {})) });
    await new Promise((r) => setTimeout(r, 10));
    if (name === 'stock_count' && window.__APPLY && args.p_counted_qty > 0) DB.stock_balance_lines.push({ item_id: args.p_item_id, lot_id: null, length_mm: args.p_length_mm || null, location_id: args.p_location_id, qty: args.p_counted_qty }); // saldo näkyviin
    if (name === 'stock_count') return { data: { before: 3, counted: args.p_counted_qty, diff: args.p_counted_qty - 3, day: args.p_happened_on }, error: null };
    if (name === 'stock_item_for_product') return { data: (DB.stock_items.find((i) => i.product_id === args.p_product_id) || {}).id, error: null };
    if (name === 'stock_create_item') { // migraatio v7: p_kate_percent; __NO_V7 = kanta ennen migraatiota (PostgREST ei löydä funktiota)
      if (window.__NO_V7 && 'p_kate_percent' in args) return err('PGRST202', 'Could not find the function public.stock_create_item in the schema cache');
      const cat = DB.product_categories.find((c) => c.name === args.p_category), lot = cat.stock_mode === 'lot_length', item = uuid(), prod = lot ? null : uuid();
      const k = args.p_kate_percent === undefined ? null : args.p_kate_percent;
      if (!lot) DB.products.push({ id: prod, code: '4099', name: args.p_name, unit: args.p_unit, category: args.p_category, active: true, status: 'stock_only', pricing_model: 'simple', supplier_code: null, barcode: null, vat_percent: 25.5, ostohinta: args.p_unit_cost, kate_percent: k || 0, price: k !== null && args.p_unit_cost ? args.p_unit_cost * (1 + k) : 0 });
      DB.stock_items.push({ id: item, name: args.p_name, kind: cat.stock_mode, unit: args.p_unit, product_id: prod, category: args.p_category, active: true, width_mm: args.p_width_mm, thickness_mm: args.p_thickness_mm, unit_cost: lot ? args.p_unit_cost : null, supplier_code: null });
      return { data: { item_id: item, product_id: prod, code: lot ? null : '4099' }, error: null };
    }
    return err('42883', 'no function ' + name);
  }
  if (window.__SEED) window.__SEED(DB); // testin omat lisärivit
  window.supabase = { createClient: () => ({ from, rpc, auth: { signOut: async () => ({}), getSession: async () => ({ data: { session: {} } }) } }) };
})();
