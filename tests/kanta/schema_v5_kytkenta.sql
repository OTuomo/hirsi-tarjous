-- Hinnasto ↔ varasto -kytkentä sellaisena kuin se on oikeassa kannassa ennen migraatiota v6 (haettu 11.12.2026).
-- schema_v4.sql:stä nämä puuttuivat. Ladataan test_v6.mjs:ssä schema_v4 + migraatio v5 jälkeen.

-- products.price on oikeassa kannassa pakollinen, oletus 0
update public.products set price = 0 where price is null;
alter table public.products alter column price set default 0, alter column price set not null;

-- varastonimikkeen lisäys (oikean kannan policy)
create policy si_ins on public.stock_items for insert to authenticated with check (created_by = auth.uid());

create or replace function public.next_product_code(p_category text)
returns text language plpgsql set search_path = public, pg_temp
as $$
declare v_from integer; v_to integer; v_code integer;
begin
  select code_from, code_to into v_from, v_to from public.product_categories where name = p_category;
  if v_from is null or v_to is null then return null; end if;
  select min(n) into v_code from generate_series(v_from, v_to) n
   where not exists (select 1 from public.products
                      where code ~ '^[0-9]{1,6}$' and code::integer = n);
  return v_code::text;
end $$;

create or replace function public.products_category_sync()
returns trigger language plpgsql security definer set search_path = public, pg_temp
as $$
begin
  update public.stock_items
     set category = new.category
   where product_id = new.id
     and category is distinct from new.category;
  return null;
end $$;
create trigger products_category_sync_trg after update of category on public.products
  for each row when (old.category is distinct from new.category) execute function public.products_category_sync();

create or replace function public.stock_items_category_from_product()
returns trigger language plpgsql set search_path = public, pg_temp
as $$
declare v_cat text;
begin
  if new.product_id is null then
    return new;
  end if;
  select category into v_cat from public.products where id = new.product_id;
  if tg_op = 'INSERT' or new.product_id is distinct from old.product_id then
    new.category := v_cat;
  elsif new.category is distinct from old.category
        and pg_trigger_depth() = 1
        and new.category is distinct from v_cat then
    raise exception 'Hinnastoon linkitetyn nimikkeen kategoria tulee hinnastosta' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger stock_items_category_trg before insert or update on public.stock_items
  for each row execute function public.stock_items_category_from_product();

create or replace function public.stock_items_kind_guard()
returns trigger language plpgsql set search_path = public, pg_temp
as $$
begin
  if new.kind is distinct from old.kind then
    if old.kind = 'lot_length' or new.kind = 'lot_length' then
      raise exception 'Nippu-nimikkeen tyyppiä ei voi vaihtaa' using errcode = '23514';
    end if;
    if exists (select 1 from public.stock_movements where item_id = old.id) then
      raise exception 'Tyyppiä ei voi vaihtaa, koska nimikkeellä on jo kirjauksia' using errcode = '23514';
    end if;
  end if;
  return new;
end $$;
create trigger stock_items_kind_guard_trg before update on public.stock_items
  for each row execute function public.stock_items_kind_guard();

create or replace function public.stock_item_for_product(p_product_id uuid, p_kind text default null)
returns uuid language plpgsql set search_path = public, pg_temp
as $$
declare v_item uuid; v_name text; v_code text; v_unit text; v_mode text; v_kind text;
begin
  select id into v_item from public.stock_items where product_id = p_product_id;
  if v_item is not null then return v_item; end if;
  select p.name, p.code, coalesce(nullif(btrim(p.unit), ''), 'kpl'), c.stock_mode
    into v_name, v_code, v_unit, v_mode
    from public.products p left join public.product_categories c on c.name = p.category
   where p.id = p_product_id;
  if v_name is null then
    raise exception 'Tuotetta ei löydy' using errcode = '23514';
  end if;
  v_kind := coalesce(p_kind, v_mode, 'piece');
  if v_kind = 'none' then v_kind := 'piece'; end if;
  if v_kind not in ('piece', 'length_piece') then
    raise exception 'Nipputuote luodaan varastossa nippunimikkeenä' using errcode = '22023';
  end if;
  if exists (select 1 from public.stock_items where lower(btrim(name)) = lower(btrim(v_name))) then
    v_name := left(btrim(v_name), 70) || ' (' || coalesce(v_code, '?') || ')';
  end if;
  insert into public.stock_items (name, kind, unit, product_id)
  values (left(btrim(v_name), 80), v_kind, left(v_unit, 10), p_product_id)
  returning id into v_item;
  return v_item;
end $$;

create or replace function public.stock_create_item(p_name text, p_category text, p_unit text default 'kpl', p_kind text default null,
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
grant execute on function public.next_product_code(text), public.stock_item_for_product(uuid, text),
  public.stock_create_item(text, text, text, text, text, text, numeric, integer, integer) to authenticated;
