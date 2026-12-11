// Mock-Supabase print_varastoarvo.html:n testeihin: muistinvarainen kanta (vain luku).
// Siemendata voidaan korvata ennen sivun latausta: window.__SEED = { stock_items, products, stock_balance_lines, product_categories }
(function () {
  const P = {
    rulla: 'aaaaaaaa-0000-4000-8000-000000000001', alusta: 'aaaaaaaa-0000-4000-8000-000000000002', ruuvipkt: 'aaaaaaaa-0000-4000-8000-000000000003',
    pelti: 'aaaaaaaa-0000-4000-8000-000000000004', kara: 'aaaaaaaa-0000-4000-8000-000000000005', ilmainen: 'aaaaaaaa-0000-4000-8000-000000000006',
    paneeli1: 'aaaaaaaa-0000-4000-8000-000000000007', paneeli2: 'aaaaaaaa-0000-4000-8000-000000000008', tyhja: 'aaaaaaaa-0000-4000-8000-000000000009'
  };
  const I = {
    rulla: 'bbbbbbbb-0000-4000-8000-000000000001', alusta: 'bbbbbbbb-0000-4000-8000-000000000002', ruuvipkt: 'bbbbbbbb-0000-4000-8000-000000000003',
    pelti: 'bbbbbbbb-0000-4000-8000-000000000004', kara: 'bbbbbbbb-0000-4000-8000-000000000005', ilmainen: 'bbbbbbbb-0000-4000-8000-000000000006',
    vanhapelti: 'bbbbbbbb-0000-4000-8000-000000000007', n100x200: 'bbbbbbbb-0000-4000-8000-000000000008', n25x175: 'bbbbbbbb-0000-4000-8000-000000000009',
    ruuvi: 'bbbbbbbb-0000-4000-8000-00000000000a', tyhja: 'bbbbbbbb-0000-4000-8000-00000000000b'
  };
  const L1 = '11111111-1111-4111-8111-111111111111';
  const LOT = { a: 'cccccccc-0000-4000-8000-000000000001', b: 'cccccccc-0000-4000-8000-000000000002', c: 'cccccccc-0000-4000-8000-000000000003' };
  const prod = (id, code, name, category, unit, extra) => Object.assign({ id, code, name, category, unit, pricing_model: 'simple', ostohinta: 1, kuutiohinta: null, kpl: 1, aihio_leveys: null, aihio_paksuus: null }, extra || {});
  const item = (id, name, kind, extra) => Object.assign({ id, name, kind, unit: 'kpl', product_id: null, category: null, unit_cost: null, width_mm: null, thickness_mm: null, active: true }, extra || {});
  const line = (item_id, qty, extra) => Object.assign({ item_id, lot_id: null, length_mm: null, location_id: null, qty, jm: null, m3: null }, extra || {});
  const lenLine = (item_id, len, qty, extra) => line(item_id, qty, Object.assign({ length_mm: len, jm: len * qty / 1000 }, extra || {}));
  const lotLine = (item_id, lot, len, qty, w, t) => line(item_id, qty, { lot_id: lot, length_mm: len, jm: len * qty / 1000, m3: len * qty / 1000 * w * t / 1e6 });
  const SEED = {
    product_categories: [
      { name: 'Hirret', sort_order: 0 }, { name: 'Höylätty', sort_order: 1 }, { name: 'Pienrauta', sort_order: 2 },
      { name: 'Tarvikkeet', sort_order: 3 }, { name: 'Kattotarvikkeet', sort_order: 4 }
    ],
    products: [
      prod(P.rulla, '4000', 'Rullasalpa', 'Pienrauta', 'Kpl', { ostohinta: 4.27 }),
      prod(P.alusta, '5004', 'Kiukaan asennusalusta Narvi', 'Tarvikkeet', 'kpl', { ostohinta: null }),
      prod(P.ruuvipkt, '4010', 'Ruuvi 5x50 (pkt)', 'Pienrauta', 'Kpl', { ostohinta: 20, kpl: 10 }),
      prod(P.pelti, '7000', 'Räystäspelti', 'Kattotarvikkeet', 'jm', { ostohinta: 2.5 }),
      prod(P.kara, '3103', 'Karapuu 134', 'Höylätty', 'jm', { pricing_model: 'cubic', kuutiohinta: 280, aihio_leveys: 150, aihio_paksuus: 50, ostohinta: null }),
      prod(P.ilmainen, '5030', 'Mainoskynä', 'Tarvikkeet', 'kpl', { ostohinta: 0 }),
      prod(P.paneeli1, '3059', 'Paneeli 17x169', 'Höylätty', 'jm', { pricing_model: 'cubic', kuutiohinta: 270, aihio_leveys: 25, aihio_paksuus: 175 }),
      prod(P.paneeli2, '3060', 'Piilupaneeli 17x169', 'Höylätty', 'jm', { pricing_model: 'cubic', kuutiohinta: 275, aihio_leveys: 175, aihio_paksuus: 25 }),
      prod(P.tyhja, '5031', 'Ei saldoa', 'Tarvikkeet', 'kpl', { ostohinta: 9 })
    ],
    stock_items: [
      item(I.rulla, 'Rullasalpa', 'piece', { product_id: P.rulla, category: 'Pienrauta', unit: 'Kpl' }),
      item(I.alusta, 'Kiukaan asennusalusta Narvi', 'piece', { product_id: P.alusta, category: 'Tarvikkeet' }),
      item(I.ruuvipkt, 'Ruuvi 5x50 (pkt)', 'piece', { product_id: P.ruuvipkt, category: 'Pienrauta' }),
      item(I.pelti, 'Räystäspelti', 'length_piece', { product_id: P.pelti, category: 'Kattotarvikkeet' }),
      item(I.kara, 'Karapuu 134', 'length_piece', { product_id: P.kara, category: 'Höylätty' }),
      item(I.ilmainen, 'Mainoskynä', 'piece', { product_id: P.ilmainen, category: 'Tarvikkeet' }),
      item(I.vanhapelti, 'Huopakaton räystäspelti', 'length_piece', {}),
      item(I.n100x200, '100x200', 'lot_length', { width_mm: 200, thickness_mm: 100, unit_cost: 300 }),
      item(I.n25x175, '25x175', 'lot_length', { width_mm: 175, thickness_mm: 25 }),
      item(I.ruuvi, 'Testiruuvi <b>', 'piece', { unit_cost: 0.15, category: 'Pienrauta' }),
      item(I.tyhja, 'Ei saldoa', 'piece', { product_id: P.tyhja, category: 'Tarvikkeet' })
    ],
    stock_balance_lines: [
      line(I.rulla, 12, { location_id: L1 }), line(I.rulla, 3),            // 15 × 4,27 = 64,05
      line(I.alusta, 3),                                                    // hinta puuttuu
      line(I.ruuvipkt, 2),                                                  // 2 × 20 = 40 (pakkauskoko 10 → varoitus)
      lenLine(I.pelti, 2500, 3), lenLine(I.pelti, 3000, 2),                 // 13,5 jm × 2,5 = 33,75
      lenLine(I.kara, 5000, 2),                                             // 10 jm × 0,15 × 0,05 = 0,075 m³ × 280 = 21
      line(I.ilmainen, 5),                                                  // ostohinta 0 → puuttuu
      lenLine(I.vanhapelti, 2000, 4),                                       // €/jm puuttuu
      lotLine(I.n100x200, LOT.a, 6000, 10, 200, 100), lotLine(I.n100x200, LOT.b, 4500, 4, 200, 100), // 1,56 m³ × 300 = 468
      lotLine(I.n25x175, LOT.c, 4200, 50, 175, 25),                         // €/m³ puuttuu, ehdokkaat 3059 + 3060
      line(I.ruuvi, 100)                                                    // 100 × 0,15 = 15
    ]
  };
  // Yhteensä 64,05 + 40 + 33,75 + 21 + 468 + 15 = 641,80 €; hinta puuttuu 4 nimikkeeltä
  const DB = window.__DB = Object.assign({}, SEED, window.__SEED || {});
  window.__IDS = { P, I };
  window.__LOG = [];
  window.__FAIL = Object.assign({}, window.__PREFAIL || {});
  const err = (code, message) => ({ data: null, error: { code, message } });
  function exec(st) {
    window.__LOG.push({ table: st.table, op: st.op, range: st.range });
    if (st.op !== 'select') return err('42501', 'mock: vain lukeminen sallittu');
    if (window.__FAIL[st.table]) return err('42P01', 'relation does not exist');
    const T = DB[st.table]; if (!T) return err('42P01', 'no table ' + st.table);
    let d = T.map((r) => Object.assign({}, r));
    if (st.range) d = d.slice(st.range[0], st.range[1] + 1);
    return { data: d, error: null };
  }
  function from(table) {
    const st = { table, op: 'select', range: null };
    const b = {
      select() { return b; }, order() { return b; }, eq() { return b; }, gt() { return b; }, not() { return b; },
      range(a, z) { st.range = [a, z]; return b; },
      insert() { st.op = 'insert'; return b; }, update() { st.op = 'update'; return b; }, delete() { st.op = 'delete'; return b; },
      then(res, rej) { return new Promise((r) => setTimeout(r, 5)).then(() => exec(st)).then(res, rej); }
    };
    return b;
  }
  async function rpc(name) { window.__LOG.push({ rpc: name }); return err('42883', 'no function'); }
  window.supabase = { createClient: () => ({ from, rpc, auth: { signOut: async () => ({}), getSession: async () => ({ data: { session: {} } }) } }) };
})();
