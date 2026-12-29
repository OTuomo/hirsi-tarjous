// Muistinvarainen supabase-js-mock virhetesteille. window.__DB = siemen, window.__FAIL = { 'taulu.op': {error, status} }.
(function () {
  window.__LOG = []; window.__FAIL = window.__FAIL || {};
  const user = { id: 'u1', email: 'testi@example.com' };
  function from(table) {
    let op = 'select', body = null, one = false;
    const q = new Proxy({}, { get(_, k) {
      if (k === 'then') return (res, rej) => {
        if (op !== 'select') window.__LOG.push({ t: table, op, body });
        const f = window.__FAIL[table + '.' + op];
        let data = JSON.parse(JSON.stringify((window.__DB || {})[table] || []));
        if (op === 'insert') data = [].concat(body).map((r, i) => Object.assign({ id: 'new' + i }, r));
        const out = f ? { data: null, error: f.error, status: f.status } : { data: one ? data[0] : data, error: null, status: 200 };
        return Promise.resolve(out).then(res, rej);
      };
      if (['insert', 'update', 'delete'].includes(k)) return b => { op = k; body = b; return q; };
      if (k === 'single' || k === 'maybeSingle') return () => { one = true; return q; };
      return () => q;
    } });
    return q;
  }
  const client = { from, rpc: () => from('rpc'), auth: {
    getSession: async () => ({ data: { session: { user } } }), getUser: async () => ({ data: { user } }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }), signOut: async () => ({}) } };
  window.supabase = { createClient: () => client };
  const L = new Proxy(function () {}, { get: (_, k) => k === 'then' ? undefined : L, apply: () => L });
  window.L = L;
})();
