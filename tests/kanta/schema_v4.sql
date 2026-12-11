-- Varaston kantarakenne v4:n jälkeen (tila 11.12.2026) PGlite-testejä varten — EI dataa.
-- Koottu oikean kannan määrityksistä (pg_get_functiondef / pg_get_viewdef / pg_constraint / pg_policies).
-- Mukana vain varaston kannalta olennaiset taulut ja sarakkeet. Supabasen auth-skeema on korvattu pienellä jäljitelmällä:
--   auth.uid() lukee asetuksen request.jwt.claim.sub (testissä: select set_config('request.jwt.claim.sub', '<uuid>', false)).
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon; end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated; end if;
end $$;
create schema if not exists auth;
create table auth.users (id uuid primary key);
create or replace function auth.uid() returns uuid language sql stable as
$$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
grant usage on schema auth to authenticated, anon;
grant execute on function auth.uid() to authenticated, anon;
grant usage on schema public to authenticated, anon;

create table public.product_categories (
  id uuid primary key default gen_random_uuid(),
  name text not null unique check (name = btrim(name) and char_length(name) between 1 and 40),
  code_from integer, code_to integer,
  pricing_default text not null default 'simple' check (pricing_default in ('simple', 'cubic')),
  stock_mode text not null default 'piece' check (stock_mode in ('none', 'piece', 'lot_length', 'length_piece')),
  sort_order integer not null default 0, active boolean not null default true,
  created_at timestamptz not null default now(), created_by uuid references auth.users(id)
);
create table public.products (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  code text constraint products_code_unique unique, name text, unit text, price numeric, vat_percent numeric,
  category text references public.product_categories(name) on update cascade,
  active boolean default true, pricing_model text, ostohinta numeric, kate_percent numeric, kuutiohinta numeric,
  tyosto_kuutio numeric, salvostus_kuutio numeric, leveys numeric, mitta numeric, kpl numeric,
  aihio_leveys numeric, aihio_paksuus numeric, status text, varasto_maara numeric, varasto_alaraja numeric,
  is_assembly boolean, is_shop_product boolean, barcode text,
  supplier_code text check (supplier_code is null or char_length(btrim(supplier_code)) between 1 and 60)
);
create unique index products_barcode_unique on public.products (barcode) where barcode is not null;
create table public.stock_grades (id uuid primary key default gen_random_uuid(), code text not null, name text not null, active boolean not null default true);
create table public.stock_locations (
  id uuid primary key default gen_random_uuid(), parent_id uuid references public.stock_locations(id),
  name text not null check (char_length(btrim(name)) between 1 and 60), active boolean not null default true,
  created_by uuid default auth.uid() references auth.users(id), created_at timestamptz not null default now()
);
create unique index stock_locations_name_uq on public.stock_locations (coalesce(parent_id, '00000000-0000-0000-0000-000000000000'::uuid), lower(btrim(name)));
create table public.stock_items (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(btrim(name)) between 1 and 80),
  kind text not null check (kind in ('lot_length', 'piece', 'length_piece')),
  width_mm integer, thickness_mm integer,
  unit text not null default 'kpl' check (char_length(btrim(unit)) between 1 and 10),
  product_id uuid references public.products(id),
  active boolean not null default true,
  created_by uuid default auth.uid() references auth.users(id), created_at timestamptz not null default now(),
  category text references public.product_categories(name) on update cascade,
  unit_cost numeric(12,4) check (unit_cost is null or unit_cost >= 0),
  finished_width_mm integer, finished_thickness_mm integer, supplier_code text,
  constraint stock_items_dims_chk check (((kind = 'lot_length' and width_mm between 1 and 1000 and thickness_mm between 1 and 1000)
    or (kind in ('piece', 'length_piece') and width_mm is null and thickness_mm is null)) is true)
);
create unique index stock_items_name_uq on public.stock_items (lower(btrim(name)));
create unique index stock_items_product_uq on public.stock_items (product_id) where product_id is not null;
create table public.stock_lots (
  id uuid primary key default gen_random_uuid(),
  item_id uuid not null references public.stock_items(id),
  package_no text not null check (package_no ~ '^[0-9A-Za-zÅÄÖåäö._/ -]{1,40}$'),
  grade_id uuid references public.stock_grades(id),
  arrived_on date not null default current_date,
  note text check (note is null or char_length(note) <= 500),
  created_by uuid not null default auth.uid() references auth.users(id), created_at timestamptz not null default now(),
  deleted_at timestamptz, location_id uuid references public.stock_locations(id),
  constraint stock_lots_id_item_uq unique (id, item_id)
);
create unique index stock_lots_pkg_uq on public.stock_lots (item_id, lower(btrim(package_no))) where deleted_at is null;
create table public.stock_movements (
  id uuid primary key default gen_random_uuid(),
  item_id uuid not null references public.stock_items(id),
  lot_id uuid, length_mm integer check (length_mm is null or length_mm between 100 and 20000),
  location_id uuid references public.stock_locations(id),
  qty integer not null check (qty <> 0 and abs(qty) <= 100000),
  reason text not null check (reason in ('saapuminen', 'myynti', 'tuotanto', 'korjaus', 'havikki', 'siirto')),
  ref text check (ref is null or char_length(ref) <= 100), note text check (note is null or char_length(note) <= 500),
  created_by uuid not null default auth.uid() references auth.users(id), created_at timestamptz not null default now(),
  constraint stock_movements_lot_fk foreign key (lot_id, item_id) references public.stock_lots(id, item_id),
  constraint stock_movements_lot_len_chk check (lot_id is null or length_mm is not null),
  constraint stock_movements_sign_chk check ((reason = 'saapuminen' and qty > 0) or (reason in ('myynti', 'tuotanto', 'havikki') and qty < 0) or reason in ('korjaus', 'siirto'))
);
create index stock_movements_item_idx on public.stock_movements (item_id, created_at desc);
create table public.stock_balances (
  id uuid primary key default gen_random_uuid(),
  item_id uuid not null references public.stock_items(id), lot_id uuid references public.stock_lots(id),
  length_mm integer, location_id uuid references public.stock_locations(id),
  qty integer not null constraint stock_balances_qty_nonneg check (qty >= 0),
  updated_at timestamptz not null default now()
);
create unique index stock_balances_pos_uq on public.stock_balances (item_id, coalesce(lot_id, '00000000-0000-0000-0000-000000000000'::uuid), coalesce(length_mm, 0), coalesce(location_id, '00000000-0000-0000-0000-000000000000'::uuid));

-- Triggerit (v4)
create or replace function public.stock_movements_immutable() returns trigger language plpgsql set search_path = public, pg_temp as $$
begin
  raise exception 'Varastokirjausta ei voi muokata tai poistaa — tee korjaus vastakirjauksella' using errcode = '42501';
end $$;
create trigger stock_movements_immutable_trg before update or delete on public.stock_movements for each row execute function public.stock_movements_immutable();

create or replace function public.stock_movements_validate() returns trigger language plpgsql set search_path = public, pg_temp as $$
declare v_kind text; v_active boolean;
begin
  select kind, active into v_kind, v_active from public.stock_items where id = new.item_id;
  if v_kind is null then raise exception 'Nimikettä ei löydy' using errcode = '23514'; end if;
  if not v_active and new.qty > 0 then raise exception 'Nimike on poistettu käytöstä' using errcode = '23514'; end if;
  if v_kind = 'lot_length' and new.lot_id is null then raise exception 'Nimike on nippu-nimike: kirjaus tehdään nipulle' using errcode = '23514'; end if;
  if v_kind <> 'lot_length' and new.lot_id is not null then raise exception 'Nimike ei ole nippu-nimike' using errcode = '23514'; end if;
  if v_kind = 'piece' and new.length_mm is not null then raise exception 'Kappaletavaralla ei ole pituutta' using errcode = '23514'; end if;
  if v_kind = 'length_piece' and new.length_mm is null then raise exception 'Pituustavaralle pitää antaa pituus' using errcode = '23514'; end if;
  if new.lot_id is not null and new.location_id is null and new.reason <> 'siirto' then
    select location_id into new.location_id from public.stock_lots where id = new.lot_id;
  end if;
  if new.location_id is not null and new.qty > 0 and exists (select 1 from public.stock_locations where id = new.location_id and not active) then
    raise exception 'Varastopaikka on poistettu käytöstä' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger stock_movements_validate_trg before insert on public.stock_movements for each row execute function public.stock_movements_validate();

create or replace function public.stock_apply_movement() returns trigger language plpgsql security definer set search_path = public, pg_temp as $$
begin
  update public.stock_balances set qty = qty + new.qty, updated_at = now()
   where item_id = new.item_id
     and coalesce(lot_id, '00000000-0000-0000-0000-000000000000'::uuid) = coalesce(new.lot_id, '00000000-0000-0000-0000-000000000000'::uuid)
     and coalesce(length_mm, 0) = coalesce(new.length_mm, 0)
     and coalesce(location_id, '00000000-0000-0000-0000-000000000000'::uuid) = coalesce(new.location_id, '00000000-0000-0000-0000-000000000000'::uuid);
  if not found then
    if new.qty < 0 then raise exception 'Saldo ei riitä: tällä nipulla/pituudella ei ole saldoa' using errcode = '23514'; end if;
    insert into public.stock_balances (item_id, lot_id, length_mm, location_id, qty) values (new.item_id, new.lot_id, new.length_mm, new.location_id, new.qty);
  end if;
  return new;
end $$;
create trigger stock_movements_apply_trg after insert on public.stock_movements for each row execute function public.stock_apply_movement();

-- RPC:t (v4)
create function public.stock_count(p_item_id uuid, p_location_id uuid, p_counted_qty integer, p_length_mm integer default null, p_ref text default null, p_note text default null)
returns jsonb language plpgsql security definer set search_path = public, pg_temp as $$
declare v_kind text; v_before integer; v_diff integer;
begin
  if auth.uid() is null then raise exception 'Kirjaudu sisään' using errcode = '42501'; end if;
  select kind into v_kind from public.stock_items where id = p_item_id;
  if v_kind is null then raise exception 'Nimikettä ei löydy' using errcode = '23514'; end if;
  if v_kind = 'lot_length' then raise exception 'Nipputavara inventoidaan nippuina, ei tällä' using errcode = '22023'; end if;
  if v_kind = 'piece' and p_length_mm is not null then raise exception 'Kappaletavaralla ei ole pituutta' using errcode = '22023'; end if;
  if v_kind = 'length_piece' and (p_length_mm is null or p_length_mm not between 100 and 20000) then raise exception 'Anna pituus (0,1–20 m)' using errcode = '22023'; end if;
  if p_counted_qty is null or p_counted_qty < 0 or p_counted_qty > 100000 then raise exception 'Laskettu määrä pitää olla 0–100 000' using errcode = '22023'; end if;
  perform pg_advisory_xact_lock(hashtextextended('stock_count:' || p_item_id || ':' || coalesce(p_location_id::text, '-') || ':' || coalesce(p_length_mm, 0), 0));
  select qty into v_before from public.stock_balances where item_id = p_item_id and lot_id is null and length_mm is not distinct from p_length_mm and location_id is not distinct from p_location_id for update;
  v_before := coalesce(v_before, 0);
  v_diff := p_counted_qty - v_before;
  if v_diff <> 0 then
    insert into public.stock_movements (item_id, length_mm, location_id, qty, reason, ref, note)
    values (p_item_id, p_length_mm, p_location_id, v_diff, 'korjaus', left(coalesce(nullif(btrim(p_ref), ''), 'Inventaario'), 100), nullif(btrim(p_note), ''));
  end if;
  return jsonb_build_object('before', v_before, 'counted', p_counted_qty, 'diff', v_diff);
end $$;

create or replace function public.stock_receive_lot(p_item_id uuid, p_package_no text, p_grade_id uuid, p_arrived_on date, p_note text, p_lines jsonb, p_location_id uuid default null)
returns uuid language plpgsql set search_path = public, pg_temp as $$
declare v_lot uuid; v_line jsonb; v_len integer; v_qty integer; v_seen integer[] := '{}';
begin
  if p_lines is null or jsonb_typeof(p_lines) <> 'array' or jsonb_array_length(p_lines) = 0 then raise exception 'Nipulla pitää olla vähintään yksi pituusrivi' using errcode = '22023'; end if;
  insert into public.stock_lots (item_id, package_no, grade_id, arrived_on, note, location_id)
  values (p_item_id, btrim(p_package_no), p_grade_id, coalesce(p_arrived_on, current_date), nullif(btrim(p_note), ''), p_location_id) returning id into v_lot;
  for v_line in select * from jsonb_array_elements(p_lines) loop
    v_len := (v_line ->> 'length_mm')::integer; v_qty := (v_line ->> 'qty')::integer;
    if v_len is null or v_qty is null or v_qty <= 0 then raise exception 'Virheellinen pituusrivi' using errcode = '22023'; end if;
    if v_len = any (v_seen) then raise exception 'Sama pituus on annettu kahdesti' using errcode = '22023'; end if;
    v_seen := v_seen || v_len;
    insert into public.stock_movements (item_id, lot_id, length_mm, location_id, qty, reason) values (p_item_id, v_lot, v_len, p_location_id, v_qty, 'saapuminen');
  end loop;
  return v_lot;
end $$;

create or replace function public.stock_move_lot(p_lot_id uuid, p_to_location_id uuid, p_note text default null)
returns integer language plpgsql security definer set search_path = public, pg_temp as $$
declare v_item uuid; v_deleted timestamptz; r record; n integer := 0;
begin
  if auth.uid() is null then raise exception 'Kirjaudu sisään' using errcode = '42501'; end if;
  select item_id, deleted_at into v_item, v_deleted from public.stock_lots where id = p_lot_id for update;
  if v_item is null then raise exception 'Nippua ei löydy' using errcode = '23514'; end if;
  if v_deleted is not null then raise exception 'Nippu on poistettu' using errcode = '23514'; end if;
  update public.stock_lots set location_id = p_to_location_id where id = p_lot_id;
  for r in select length_mm, location_id, qty from public.stock_balances where lot_id = p_lot_id and qty > 0 and location_id is distinct from p_to_location_id order by length_mm for update loop
    insert into public.stock_movements (item_id, lot_id, length_mm, location_id, qty, reason, ref, note) values
      (v_item, p_lot_id, r.length_mm, r.location_id, -r.qty, 'siirto', 'Siirto', nullif(btrim(p_note), '')),
      (v_item, p_lot_id, r.length_mm, p_to_location_id, r.qty, 'siirto', 'Siirto', nullif(btrim(p_note), ''));
    n := n + 1;
  end loop;
  return n;
end $$;

create view public.stock_balance_lines with (security_invoker = true) as
select b.item_id, i.name as item_name, i.kind, i.unit, i.product_id, i.category, b.lot_id, l.package_no, b.length_mm, b.location_id, loc.name as location_name, b.qty,
  case when b.length_mm is not null then (b.length_mm * b.qty)::numeric / 1000.0 end as jm,
  case when i.kind = 'lot_length' then (b.length_mm * b.qty)::numeric / 1000.0 * i.width_mm::numeric * i.thickness_mm::numeric / 1000000.0 end as m3
from public.stock_balances b join public.stock_items i on i.id = b.item_id
left join public.stock_lots l on l.id = b.lot_id left join public.stock_locations loc on loc.id = b.location_id
where b.qty > 0 and (b.lot_id is null or l.deleted_at is null);

-- RLS ja oikeudet (v4)
alter table public.products enable row level security;
alter table public.product_categories enable row level security;
alter table public.stock_items enable row level security;
alter table public.stock_lots enable row level security;
alter table public.stock_locations enable row level security;
alter table public.stock_movements enable row level security;
alter table public.stock_balances enable row level security;
create policy p_all on public.products for all to authenticated using (true) with check (true);
create policy pc_sel on public.product_categories for select to authenticated using (true);
create policy si_sel on public.stock_items for select to authenticated using (true);
create policy si_upd on public.stock_items for update to authenticated using (true) with check (true);
create policy sl_sel on public.stock_lots for select to authenticated using (true);
create policy sl_ins on public.stock_lots for insert to authenticated with check (created_by = auth.uid());
create policy sl_upd on public.stock_lots for update to authenticated using (true) with check (true);
create policy loc_sel on public.stock_locations for select to authenticated using (true);
create policy sm_sel on public.stock_movements for select to authenticated using (true);
create policy sm_ins on public.stock_movements for insert to authenticated with check (created_by = auth.uid());
create policy sb_sel on public.stock_balances for select to authenticated using (true);
grant select, insert, update, delete on public.products to authenticated;
grant select on public.product_categories, public.stock_locations, public.stock_balances, public.stock_balance_lines to authenticated;
grant select, insert, update on public.stock_items, public.stock_lots to authenticated;
grant select, insert on public.stock_movements to authenticated;
