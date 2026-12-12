// Yleinen tyhjä mock-Supabase siirtymänappien testiin (12.12.2026).
// Jokainen kysely palauttaa tyhjän listan — testi ei tarvitse dataa, vain sivun rungon.
// Sivun oma koodi voi silti kaatua tyhjään dataan; siirtymänapit ovat omassa script-lohkossaan, joten ne toimivat silti.
(function () {
  const result = { data: [], error: null, count: 0 };
  function chain() {
    const fn = function () { return proxy; };
    const proxy = new Proxy(fn, {
      get(_, prop) {
        if (prop === 'then') return (res, rej) => Promise.resolve(result).then(res, rej);
        if (prop === 'single' || prop === 'maybeSingle') return () => Promise.resolve({ data: null, error: null });
        return proxy;
      },
      apply() { return proxy; }
    });
    return proxy;
  }
  const session = { user: { id: '00000000-0000-4000-8000-000000000001', email: 'testi@example.com' } };
  const client = {
    from: () => chain(),
    rpc: () => chain(),
    channel: () => ({ on() { return this; }, subscribe() { return this; } }),
    removeChannel() {},
    storage: { from: () => chain() },
    auth: {
      getSession: async () => ({ data: { session }, error: null }),
      getUser: async () => ({ data: { user: session.user }, error: null }),
      onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
      signOut: async () => ({ error: null })
    }
  };
  window.supabase = { createClient: () => client };
})();
