-- ═══════════════════════════════════════════════════════════════════════════
-- VARASTO — MIGRAATIO v7 (2026-12-23): kate % varaston "Uusi nimike" -ikkunaan
-- stock_create_item() saa uuden valinnaisen parametrin p_kate_percent (0.15 = 15 %):
--   hinnastoon tallentuu kate ja myyntihinta = ostohinta × (1 + kate). Ilman katetta toimii kuten ennen (hinta 0).
--   Niput: kate ohitetaan (eivät mene hinnastoon).
-- Vain funktio vaihtuu — tauluihin ja olemassa oleviin riveihin ei kosketa. Vanha sivu toimii myös v7:n jälkeen.
-- drop + create, koska uusi parametri loisi muuten toisen samannimisen funktion (kutsu olisi monitulkintainen).
-- Edellyttää v6:n. Ennen ajoa pg_dump. Peruutus: varasto_migraatio_v7_peruutus.sql (testattu PGlitellä, test_v7.mjs).
-- ═══════════════════════════════════════════════════════════════════════════
begin;
drop function public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer);
create function public.stock_create_item(p_name text, p_category text, p_unit text default 'kpl', p_kind text default null,
  p_supplier_code text default null, p_barcode text default null, p_unit_cost numeric default null,
  p_width_mm integer default null, p_thickness_mm integer default null, p_kate_percent numeric default null)
returns jsonb language plpgsql set search_path = public, pg_temp
as $$
declare
  v_mode text; v_kind text; v_prod uuid; v_code text; v_item uuid;
  v_kate numeric; v_price numeric := 0;
  v_name text := btrim(p_name);
  v_unit text := coalesce(nullif(btrim(p_unit), ''), 'kpl');
begin
  if v_name is null or v_name = '' then
    raise exception 'Anna nimikkeelle nimi' using errcode = '22023';
  end if;
  select stock_mode into v_mode from public.product_categories where name = p_category;
  if v_mode is null then
    raise exception 'Valitse kategoria' using errcode = '22023';
  end if;
  v_kind := coalesce(p_kind, v_mode);
  if v_kind not in ('piece', 'length_piece', 'lot_length') then
    raise exception 'Tämän kategorian tuotteita ei pidetä varastossa' using errcode = '22023';
  end if;
  -- Kate murtolukuna kuten products.kate_percent (0.15 = 15 %). Tyhjä = ei annettu → myyntihinta jää nollaan.
  if p_kate_percent is not null and (p_kate_percent = 'NaN'::numeric or p_kate_percent < 0 or p_kate_percent >= 10) then
    raise exception 'Tarkista kate (0–999 %%)' using errcode = '22023';
  end if;
  if p_kate_percent is not null and p_unit_cost > 0 then
    v_kate := round(p_kate_percent, 4);
    v_price := round(p_unit_cost * (1 + v_kate), 4);   -- sama kaava kuin hinnasto.html laskeMyynnin (kpl = 1)
  elsif p_kate_percent is not null then
    v_kate := round(p_kate_percent, 4);
  end if;
  if v_kind = 'lot_length' then
    insert into public.stock_items (name, kind, width_mm, thickness_mm, unit, category, unit_cost, supplier_code)
    values (v_name, 'lot_length', p_width_mm, p_thickness_mm, v_unit, p_category,
            p_unit_cost, nullif(btrim(p_supplier_code), ''))
    returning id into v_item;
  else
    perform pg_advisory_xact_lock(hashtextextended('product_code:' || p_category, 0));
    v_code := public.next_product_code(p_category);
    insert into public.products (code, name, unit, category, status, pricing_model, ostohinta, kate_percent, price, supplier_code, barcode)
    values (v_code, v_name, v_unit, p_category, 'stock_only', 'simple', p_unit_cost,
            coalesce(v_kate, 0), v_price, nullif(btrim(p_supplier_code), ''), nullif(btrim(p_barcode), ''))
    returning id into v_prod;
    insert into public.stock_items (name, kind, unit, product_id)
    values (v_name, v_kind, v_unit, v_prod)
    returning id into v_item;
  end if;
  return jsonb_build_object('item_id', v_item, 'product_id', v_prod, 'code', v_code);
end $$;
revoke all on function public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer, numeric) from public, anon;
grant execute on function public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer, numeric) to authenticated, service_role;
notify pgrst, 'reload schema';
commit;
