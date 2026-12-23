-- Peruuttaa migraation v7: stock_create_item() ilman kate-parametria (v6:n tila). Tallennetut katteet ja hinnat säilyvät.
begin;
drop function public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer, numeric);
create function public.stock_create_item(p_name text, p_category text, p_unit text default 'kpl', p_kind text default null,
  p_supplier_code text default null, p_barcode text default null, p_unit_cost numeric default null,
  p_width_mm integer default null, p_thickness_mm integer default null)
returns jsonb language plpgsql set search_path = public, pg_temp
as $$
declare
  v_mode text; v_kind text; v_prod uuid; v_code text; v_item uuid;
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
  if v_kind = 'lot_length' then
    insert into public.stock_items (name, kind, width_mm, thickness_mm, unit, category, unit_cost, supplier_code)
    values (v_name, 'lot_length', p_width_mm, p_thickness_mm, v_unit, p_category,
            p_unit_cost, nullif(btrim(p_supplier_code), ''))
    returning id into v_item;
  else
    perform pg_advisory_xact_lock(hashtextextended('product_code:' || p_category, 0));
    v_code := public.next_product_code(p_category);
    insert into public.products (code, name, unit, category, status, pricing_model, ostohinta, supplier_code, barcode)
    values (v_code, v_name, v_unit, p_category, 'stock_only', 'simple', p_unit_cost,
            nullif(btrim(p_supplier_code), ''), nullif(btrim(p_barcode), ''))
    returning id into v_prod;
    insert into public.stock_items (name, kind, unit, product_id)
    values (v_name, v_kind, v_unit, v_prod)
    returning id into v_item;
  end if;
  return jsonb_build_object('item_id', v_item, 'product_id', v_prod, 'code', v_code);
end $$;
revoke all on function public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer) from public, anon;
grant execute on function public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer) to authenticated, service_role;
notify pgrst, 'reload schema';
commit;
