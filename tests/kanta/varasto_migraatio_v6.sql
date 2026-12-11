-- ═══════════════════════════════════════════════════════════════════════════
-- VARASTO — MIGRAATIO v6 (2026-12-11)
-- Hinnastoon linkitetyn varastonimikkeen NIMI tulee aina hinnastosta (kuten kategoria jo v-kategoriat-migraatiosta).
--  1) stock_item_name_for(): nimi jonka linkitetty nimike saa — jos toisella nimikkeellä on jo sama nimi,
--     perään tuotekoodi suluissa (sama sääntö kuin stock_item_for_product, nimien uniikkius säilyy)
--  2) Hinnaston nimen tai koodin muutos päivittää varastonimikkeen nimen (products_category_sync laajennettu)
--  3) Varastossa linkitetyn nimikkeen nimeä ei voi muuttaa suoraan (stock_items_category_from_product laajennettu)
--  4) Kertakorjaus: 5017 nimeksi Sannan varastossa antama nimi, sitten kaikki linkitetyt nimet hinnaston mukaisiksi
--
-- Syy: Sanna 11.12. — hinnaston tallennus kaatui (korjattu sivulla e785eac), hän nimesi nimikkeen varastossa
-- → hinnastossa ja varastossa eri nimet. Edellyttää v5:n. Ajetaan YHTENÄ transaktiona. Ennen ajoa pg_dump.
-- Peruutus: varasto_migraatio_v6_peruutus.sql (testattu PGlitellä, test_v6.mjs).
-- ═══════════════════════════════════════════════════════════════════════════
begin;

-- ─── 1. Nimi hinnaston tuotteesta ─────────────────────────────────────────
-- Palauttaa null jos tuotteen nimi on tyhjä (silloin kutsuja pitää vanhan nimen).
create or replace function public.stock_item_name_for(p_name text, p_code text, p_item_id uuid)
returns text language sql stable set search_path = public, pg_temp
as $$
  select case
    when nullif(btrim(p_name), '') is null then null
    when exists (select 1 from public.stock_items s
                  where lower(btrim(s.name)) = lower(left(btrim(p_name), 80))
                    and s.id is distinct from p_item_id)
      then left(btrim(p_name), 70) || ' (' || coalesce(nullif(btrim(p_code), ''), '?') || ')'
    else left(btrim(p_name), 80)
  end
$$;
revoke all on function public.stock_item_name_for(text, text, uuid) from public, anon;
grant execute on function public.stock_item_name_for(text, text, uuid) to authenticated;

-- ─── 2. Hinnasto → varasto: kategoria JA nimi ─────────────────────────────
create or replace function public.products_category_sync()
returns trigger language plpgsql security definer set search_path = public, pg_temp
as $$
begin
  update public.stock_items s
     set category = new.category,
         name = coalesce(public.stock_item_name_for(new.name, new.code, s.id), s.name)
   where s.product_id = new.id
     and (s.category is distinct from new.category
          or s.name is distinct from coalesce(public.stock_item_name_for(new.name, new.code, s.id), s.name));
  return null;
end $$;

drop trigger products_category_sync_trg on public.products;
create trigger products_category_sync_trg
  after update of category, name, code on public.products
  for each row
  when (old.category is distinct from new.category or old.name is distinct from new.name or old.code is distinct from new.code)
  execute function public.products_category_sync();

-- ─── 3. Varastossa: linkitetyn kategoria ja nimi tulevat hinnastosta ──────
create or replace function public.stock_items_category_from_product()
returns trigger language plpgsql set search_path = public, pg_temp
as $$
declare v_cat text; v_pname text; v_code text; v_name text;
begin
  if new.product_id is null then
    return new;
  end if;
  select category, name, code into v_cat, v_pname, v_code from public.products where id = new.product_id;
  v_name := public.stock_item_name_for(v_pname, v_code, new.id);
  if tg_op = 'INSERT' or new.product_id is distinct from old.product_id then
    new.category := v_cat;
    -- Uusi nimike tuotteen omalla nimellä: nimi pidetään (tuplanimi kaatuu kuten ennenkin → tuplasuoja säilyy).
    -- Muu nimi (esim. stock_item_for_product:n koodi suluissa) → hinnaston mukainen.
    if tg_op = 'UPDATE' or lower(btrim(new.name)) is distinct from lower(left(btrim(v_pname), 80)) then
      new.name := coalesce(v_name, new.name);
    end if;
  else
    if new.category is distinct from old.category
       and pg_trigger_depth() = 1
       and new.category is distinct from v_cat then
      raise exception 'Hinnastoon linkitetyn nimikkeen kategoria tulee hinnastosta' using errcode = '23514';
    end if;
    if new.name is distinct from old.name
       and pg_trigger_depth() = 1
       and new.name is distinct from coalesce(v_name, old.name) then
      raise exception 'Hinnastoon linkitetyn nimikkeen nimi tulee hinnastosta' using errcode = '23514';
    end if;
  end if;
  return new;
end $$;

-- ─── 4. Kertakorjaus ──────────────────────────────────────────────────────
-- 5017: Sanna nimesi varastossa (hinnaston tallennus kaatui) → hinnastoon sama nimi
update public.products
   set name = 'Palosuojalevy 480x980mm Warma Steel'
 where code = '5017' and name = 'Palosuojalevy Warma Steel';

-- Kaikki linkitetyt nimikkeet hinnaston nimen mukaisiksi (sallittu, koska uusi nimi = hinnaston nimi)
update public.stock_items s
   set name = coalesce(public.stock_item_name_for(p.name, p.code, s.id), s.name)
  from public.products p
 where p.id = s.product_id
   and s.name is distinct from coalesce(public.stock_item_name_for(p.name, p.code, s.id), s.name);

commit;

-- Tarkistus ajon jälkeen (pitää palauttaa 0 riviä):
-- select p.code, p.name, s.name from stock_items s join products p on p.id = s.product_id
--  where s.name is distinct from stock_item_name_for(p.name, p.code, s.id);
