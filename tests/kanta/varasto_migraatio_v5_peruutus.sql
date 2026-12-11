-- ═══════════════════════════════════════════════════════════════════════════
-- VARASTO — MIGRAATIO v5:n PERUUTUS (palauttaa v4:n tilan)
-- Aja vain jos v5 pitää perua. HUOM: lukitukset ja kirjausten tapahtumapäivät häviävät.
-- Kirjaukset ja saldot säilyvät.
-- ═══════════════════════════════════════════════════════════════════════════
begin;
drop function public.stock_unlock_inventory(uuid, text);
drop function public.stock_lock_inventory(date, text);
drop function public.stock_value_lines(date);
drop table public.stock_inventory_lock_lines;
drop table public.stock_inventory_locks;
drop function public.stock_inventory_lock_lines_guard();
drop function public.stock_inventory_locks_guard();
drop function public.stock_count(uuid, uuid, integer, integer, text, text, date);

-- v4:n stock_count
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
revoke all on function public.stock_count(uuid, uuid, integer, integer, text, text) from public, anon;
grant execute on function public.stock_count(uuid, uuid, integer, integer, text, text) to authenticated;

-- v4:n stock_receive_lot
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

-- v4:n validointi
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

drop index public.stock_movements_item_day_idx;
alter table public.stock_movements drop column happened_on;
drop function public.fi_today();
commit;
