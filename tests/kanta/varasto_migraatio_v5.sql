-- ═══════════════════════════════════════════════════════════════════════════
-- VARASTO — MIGRAATIO v5 (2026-12-11)
-- 1) Tapahtumapäivä kirjauksille (stock_movements.happened_on)
-- 2) Varaston arvon laskenta kantaan: stock_value_lines(päivä) — sama logiikka raportille ja lukitukselle
-- 3) Inventaarion lukitus: stock_inventory_locks + _lines, stock_lock_inventory(), stock_unlock_inventory()
--
-- Edellyttää v4:n (claude/varasto_migraatio_v4.sql). Ajetaan YHTENÄ transaktiona (begin … commit).
-- Ennen ajoa: pg_dump. Ajon aikana kukaan ei saa kirjata varastoon (stock_movements lukitaan hetkeksi).
-- Peruutus: varasto_migraatio_v5_peruutus.sql (testattu).
-- ═══════════════════════════════════════════════════════════════════════════
begin;

-- ─── 0. Apufunktio: tämä päivä Suomen ajassa ───────────────────────────────
create or replace function public.fi_today() returns date
language sql stable set search_path = public, pg_temp
as $$ select (now() at time zone 'Europe/Helsinki')::date $$;
revoke all on function public.fi_today() from public, anon;
grant execute on function public.fi_today() to authenticated;

-- ─── 1. Tapahtumapäivä ─────────────────────────────────────────────────────
alter table public.stock_movements add column happened_on date;

-- Vanhat kirjaukset: tapahtumapäivä = tallennuspäivä Suomen ajassa.
-- Kirjauksia ei normaalisti voi päivittää (immutable-triggeri) → triggeri pois vain tämän päivityksen ajaksi.
alter table public.stock_movements disable trigger stock_movements_immutable_trg;
update public.stock_movements set happened_on = (created_at at time zone 'Europe/Helsinki')::date;
alter table public.stock_movements enable trigger stock_movements_immutable_trg;

alter table public.stock_movements
  alter column happened_on set default public.fi_today(),
  alter column happened_on set not null,
  add constraint stock_movements_happened_chk check (happened_on >= date '2020-01-01');
create index stock_movements_item_day_idx on public.stock_movements (item_id, happened_on);

-- ─── 2. Lukitustaulut ──────────────────────────────────────────────────────
create table public.stock_inventory_locks (
  id            uuid primary key default gen_random_uuid(),
  lock_date     date not null check (lock_date >= date '2020-01-01'),
  status        text not null default 'voimassa' check (status in ('voimassa', 'korvattu', 'avattu')),
  total_value   numeric not null default 0,
  item_count    integer not null default 0,
  missing_count integer not null default 0,
  valuation     text not null,
  note          text check (note is null or char_length(note) <= 500),
  created_by    uuid not null default auth.uid() references auth.users(id),
  created_at    timestamptz not null default now(),
  closed_at     timestamptz,
  closed_by     uuid references auth.users(id),
  close_reason  text check (close_reason is null or char_length(close_reason) <= 500),
  replaced_by   uuid references public.stock_inventory_locks(id) deferrable initially deferred,
  constraint stock_inventory_locks_closed_chk check ((status = 'voimassa') = (closed_at is null))
);
-- Samalle päivälle vain yksi voimassa oleva lukitus
create unique index stock_inventory_locks_active_uq on public.stock_inventory_locks (lock_date) where status = 'voimassa';

create table public.stock_inventory_lock_lines (
  lock_id        uuid not null references public.stock_inventory_locks(id),
  line_no        integer not null,
  item_id        uuid references public.stock_items(id),
  product_id     uuid,
  code           text,
  item_name      text not null,
  category       text,
  kind           text not null,
  qty            integer not null,
  jm             numeric,
  m3             numeric,
  lots           integer,
  basis          text not null,
  unit           text not null,
  amount         numeric,
  unit_price     numeric,
  price_source   text not null,
  value          numeric,
  missing_reason text,
  warn           text,
  primary key (lock_id, line_no)
);

-- Lukitusta ei voi muokata eikä poistaa; ainoa sallittu muutos: voimassa → korvattu/avattu (+ sulkemistiedot)
create or replace function public.stock_inventory_locks_guard() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'Lukittua inventaariota ei voi poistaa' using errcode = '42501';
  end if;
  if old.status <> 'voimassa' or new.status not in ('korvattu', 'avattu')
     or (new.id, new.lock_date, new.total_value, new.item_count, new.missing_count, new.valuation, new.note, new.created_by, new.created_at)
        is distinct from
        (old.id, old.lock_date, old.total_value, old.item_count, old.missing_count, old.valuation, old.note, old.created_by, old.created_at) then
    raise exception 'Lukittua inventaariota ei voi muokata' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger stock_inventory_locks_guard_trg before update or delete on public.stock_inventory_locks
  for each row execute function public.stock_inventory_locks_guard();

create or replace function public.stock_inventory_lock_lines_guard() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  raise exception 'Lukitun inventaarion rivejä ei voi muokata tai poistaa' using errcode = '42501';
end $$;
create trigger stock_inventory_lock_lines_guard_trg before update or delete on public.stock_inventory_lock_lines
  for each row execute function public.stock_inventory_lock_lines_guard();

alter table public.stock_inventory_locks enable row level security;
alter table public.stock_inventory_lock_lines enable row level security;
create policy stock_inventory_locks_select on public.stock_inventory_locks for select to authenticated using (true);
create policy stock_inventory_lock_lines_select on public.stock_inventory_lock_lines for select to authenticated using (true);
revoke all on public.stock_inventory_locks, public.stock_inventory_lock_lines from anon, authenticated;
grant select on public.stock_inventory_locks, public.stock_inventory_lock_lines to authenticated;
-- Kirjoitus vain RPC:illä (stock_lock_inventory / stock_unlock_inventory)

-- ─── 3. Kirjausten validointi: tapahtumapäivä + lukitus ────────────────────
create or replace function public.stock_movements_validate() returns trigger
language plpgsql set search_path = public, pg_temp as $$
declare v_kind text; v_active boolean; v_lock date; v_min integer;
begin
  select kind, active into v_kind, v_active from public.stock_items where id = new.item_id;
  if v_kind is null then
    raise exception 'Nimikettä ei löydy' using errcode = '23514';
  end if;
  if not v_active and new.qty > 0 then
    raise exception 'Nimike on poistettu käytöstä' using errcode = '23514';
  end if;
  if v_kind = 'lot_length' and new.lot_id is null then
    raise exception 'Nimike on nippu-nimike: kirjaus tehdään nipulle' using errcode = '23514';
  end if;
  if v_kind <> 'lot_length' and new.lot_id is not null then
    raise exception 'Nimike ei ole nippu-nimike' using errcode = '23514';
  end if;
  if v_kind = 'piece' and new.length_mm is not null then
    raise exception 'Kappaletavaralla ei ole pituutta' using errcode = '23514';
  end if;
  if v_kind = 'length_piece' and new.length_mm is null then
    raise exception 'Pituustavaralle pitää antaa pituus' using errcode = '23514';
  end if;
  if new.lot_id is not null and new.location_id is null and new.reason <> 'siirto' then
    select location_id into new.location_id from public.stock_lots where id = new.lot_id;
  end if;
  if new.location_id is not null and new.qty > 0
     and exists (select 1 from public.stock_locations where id = new.location_id and not active) then
    raise exception 'Varastopaikka on poistettu käytöstä' using errcode = '23514';
  end if;
  -- v5: tapahtumapäivä
  new.happened_on := coalesce(new.happened_on, public.fi_today());
  if new.happened_on > public.fi_today() then
    raise exception 'Päivä ei voi olla tulevaisuudessa' using errcode = '22023';
  end if;
  -- Takautuva otto ei saa viedä saldoa miinukselle valittuna päivänä eikä sen jälkeen
  -- (nykyinen saldo tarkistetaan erikseen stock_balances-triggerissä)
  if new.qty < 0 and new.happened_on < public.fi_today() then
    select min(y.bal) into v_min from (
      select (select coalesce(sum(m.qty), 0) from public.stock_movements m
               where m.item_id = new.item_id and m.lot_id is not distinct from new.lot_id
                 and m.length_mm is not distinct from new.length_mm and m.location_id is not distinct from new.location_id
                 and m.happened_on <= x.day)::integer as bal
        from (select new.happened_on as day
              union
              select m.happened_on from public.stock_movements m
               where m.item_id = new.item_id and m.lot_id is not distinct from new.lot_id
                 and m.length_mm is not distinct from new.length_mm and m.location_id is not distinct from new.location_id
                 and m.happened_on > new.happened_on) x) y;
    if coalesce(v_min, 0) + new.qty < 0 then
      raise exception 'Saldo ei riitä päivänä % (saldoa silloin tai myöhemmin vain %). Tarkista päivä ja määrä.',
        to_char(new.happened_on, 'FMDD.FMMM.YYYY'), coalesce(v_min, 0) using errcode = '23514';
    end if;
  end if;
  select max(lock_date) into v_lock from public.stock_inventory_locks where status = 'voimassa';
  if v_lock is not null and new.happened_on <= v_lock then
    raise exception 'Inventaario on lukittu % asti. Valitse myöhempi päivä tai avaa lukitus ensin (Varaston arvo -sivu).',
      to_char(v_lock, 'FMDD.FMMM.YYYY') using errcode = '23514';
  end if;
  return new;
end $$;

-- ─── 4. stock_count: laskettu määrä tietylle päivälle ──────────────────────
drop function public.stock_count(uuid, uuid, integer, integer, text, text);
create function public.stock_count(p_item_id uuid, p_location_id uuid, p_counted_qty integer,
  p_length_mm integer default null, p_ref text default null, p_note text default null, p_happened_on date default null)
returns jsonb language plpgsql security definer set search_path = public, pg_temp as $$
declare
  v_kind text; v_before integer; v_diff integer;
  v_day date := coalesce(p_happened_on, public.fi_today());
begin
  if auth.uid() is null then
    raise exception 'Kirjaudu sisään' using errcode = '42501';
  end if;
  select kind into v_kind from public.stock_items where id = p_item_id;
  if v_kind is null then
    raise exception 'Nimikettä ei löydy' using errcode = '23514';
  end if;
  if v_kind = 'lot_length' then
    raise exception 'Nipputavara inventoidaan nippuina, ei tällä' using errcode = '22023';
  end if;
  if v_kind = 'piece' and p_length_mm is not null then
    raise exception 'Kappaletavaralla ei ole pituutta' using errcode = '22023';
  end if;
  if v_kind = 'length_piece' and (p_length_mm is null or p_length_mm not between 100 and 20000) then
    raise exception 'Anna pituus (0,1–20 m)' using errcode = '22023';
  end if;
  if p_counted_qty is null or p_counted_qty < 0 or p_counted_qty > 100000 then
    raise exception 'Laskettu määrä pitää olla 0–100 000' using errcode = '22023';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(
    'stock_count:' || p_item_id || ':' || coalesce(p_location_id::text, '-') || ':' || coalesce(p_length_mm, 0), 0));
  perform 1 from public.stock_balances
   where item_id = p_item_id and lot_id is null
     and length_mm is not distinct from p_length_mm
     and location_id is not distinct from p_location_id
   for update;
  -- Saldo valitun päivän lopussa (tänään = nykyinen saldo, koska tulevia päiviä ei sallita)
  select coalesce(sum(qty), 0)::integer into v_before from public.stock_movements
   where item_id = p_item_id and lot_id is null
     and length_mm is not distinct from p_length_mm
     and location_id is not distinct from p_location_id
     and happened_on <= v_day;
  v_diff := p_counted_qty - v_before;
  if v_diff <> 0 then
    insert into public.stock_movements (item_id, length_mm, location_id, qty, reason, ref, note, happened_on)
    values (p_item_id, p_length_mm, p_location_id, v_diff, 'korjaus',
            left(coalesce(nullif(btrim(p_ref), ''), 'Inventaario'), 100),
            nullif(btrim(p_note), ''), v_day);
  end if;
  return jsonb_build_object('before', v_before, 'counted', p_counted_qty, 'diff', v_diff, 'day', v_day);
end $$;
revoke all on function public.stock_count(uuid, uuid, integer, integer, text, text, date) from public, anon;
grant execute on function public.stock_count(uuid, uuid, integer, integer, text, text, date) to authenticated;

-- ─── 5. stock_receive_lot: nipun kirjausten päivä = saapumispäivä ──────────
create or replace function public.stock_receive_lot(p_item_id uuid, p_package_no text, p_grade_id uuid, p_arrived_on date,
  p_note text, p_lines jsonb, p_location_id uuid default null)
returns uuid language plpgsql set search_path = public, pg_temp as $$
declare
  v_lot  uuid;
  v_line jsonb;
  v_len  integer;
  v_qty  integer;
  v_seen integer[] := '{}';
  v_day  date := coalesce(p_arrived_on, public.fi_today());
begin
  if p_lines is null or jsonb_typeof(p_lines) <> 'array' or jsonb_array_length(p_lines) = 0 then
    raise exception 'Nipulla pitää olla vähintään yksi pituusrivi' using errcode = '22023';
  end if;
  insert into public.stock_lots (item_id, package_no, grade_id, arrived_on, note, location_id)
  values (p_item_id, btrim(p_package_no), p_grade_id, v_day, nullif(btrim(p_note), ''), p_location_id)
  returning id into v_lot;
  for v_line in select * from jsonb_array_elements(p_lines) loop
    v_len := (v_line ->> 'length_mm')::integer;
    v_qty := (v_line ->> 'qty')::integer;
    if v_len is null or v_qty is null or v_qty <= 0 then
      raise exception 'Virheellinen pituusrivi' using errcode = '22023';
    end if;
    if v_len = any (v_seen) then
      raise exception 'Sama pituus on annettu kahdesti' using errcode = '22023';
    end if;
    v_seen := v_seen || v_len;
    insert into public.stock_movements (item_id, lot_id, length_mm, location_id, qty, reason, happened_on)
    values (p_item_id, v_lot, v_len, p_location_id, v_qty, 'saapuminen', v_day);
  end loop;
  return v_lot;
end $$;

-- ─── 6. Varaston arvo päivän lopussa ───────────────────────────────────────
-- Hintasäännöt (samat kuin print_varastoarvo.html 11.12.):
--  • hinnastoon linkitetty, simple: ostohinta €/kpl (pituustavara, jonka hinnastoyksikkö jm/m: €/jm)
--  • hinnastoon linkitetty, cubic:  kuutiohinta × m³ (pituustavaralla m³ hinnaston aihiomitoista)
--  • varaston oma nimike: unit_cost — nippu €/m³, pituustavara €/jm, kappale €/yks.
--  • hinta puuttuu / 0 → value null + missing_reason
-- Hinnat ovat nykyiset (hintahistoriaa ei ole). Saldo = kirjaukset joiden happened_on <= päivä.
-- Nippu on mukana, jos sitä ei ollut poistettu päivän päättyessä.
create or replace function public.stock_value_lines(p_date date default null)
returns table (item_id uuid, product_id uuid, code text, item_name text, category text, kind text,
  qty integer, jm numeric, m3 numeric, lots integer, basis text, unit text, amount numeric,
  unit_price numeric, price_source text, value numeric, missing_reason text, warn text, fix text, candidates jsonb)
language sql stable set search_path = public, pg_temp as $$
with d as (select coalesce(p_date, public.fi_today()) as day),
pos as (
  select m.item_id, m.lot_id, m.length_mm, sum(m.qty)::integer as qty
    from public.stock_movements m, d
   where m.happened_on <= d.day
   group by m.item_id, m.lot_id, m.length_mm
  having sum(m.qty) <> 0
),
agg as (
  select p.item_id,
         sum(p.qty)::integer as qty,
         sum(p.length_mm::numeric * p.qty / 1000) filter (where p.length_mm is not null) as jm,
         (count(distinct p.lot_id) filter (where p.qty > 0))::integer as lots,
         bool_or(p.qty < 0) as has_neg
    from pos p
    left join public.stock_lots l on l.id = p.lot_id
    cross join d
   where p.lot_id is null or l.deleted_at is null or (l.deleted_at at time zone 'Europe/Helsinki')::date > d.day
   group by p.item_id
  having sum(p.qty) <> 0
),
b as (
  select a.*, i.name as item_name, i.kind, i.unit as item_unit, i.product_id, i.unit_cost, i.width_mm, i.thickness_mm,
         coalesce(i.category, pr.category) as category,
         pr.code, pr.unit as p_unit, pr.pricing_model, pr.ostohinta, pr.kuutiohinta, pr.kpl, pr.aihio_leveys, pr.aihio_paksuus,
         case when i.kind = 'lot_length' then a.jm * i.width_mm * i.thickness_mm / 1000000 end as m3
    from agg a
    join public.stock_items i on i.id = a.item_id
    left join public.products pr on pr.id = i.product_id
),
c as (
  select b.*,
         case
           when b.product_id is not null and b.pricing_model = 'cubic' then 'm3'
           when b.product_id is not null then
             case when b.kind = 'length_piece' and lower(btrim(coalesce(b.p_unit, ''))) in ('jm', 'm') then 'jm' else 'kpl' end
           else case b.kind when 'lot_length' then 'm3' when 'length_piece' then 'jm' else 'kpl' end
         end as basis,
         case when b.product_id is null then 'nimike' when b.pricing_model = 'cubic' then 'kuutiohinta' else 'ostohinta' end as src,
         case when b.product_id is null then b.unit_cost when b.pricing_model = 'cubic' then b.kuutiohinta else b.ostohinta end as price,
         btrim(coalesce(case when b.product_id is not null then nullif(btrim(b.p_unit), '') end, nullif(btrim(b.item_unit), ''), 'kpl')) as raw_unit
    from b
),
e as (
  select c.*,
         case c.basis
           when 'kpl' then c.qty::numeric
           when 'jm' then c.jm
           else case
                  when c.kind = 'lot_length' then c.m3
                  when c.jm > 0 and c.aihio_leveys > 0 and c.aihio_paksuus > 0 then c.jm * c.aihio_leveys * c.aihio_paksuus / 1000000
                end
         end as amount
    from c
),
f as (
  select e.*,
         case
           when e.amount is null then 'Kuutiohintainen tuote, mutta m³ ei ole laskettavissa (pituus tai aihiomitta puuttuu)'
           when coalesce(e.price, 0) <= 0 then case e.src when 'kuutiohinta' then 'Kuutiohinta puuttuu' else 'Ostohinta puuttuu' end
         end as missing
    from e
)
select f.item_id, f.product_id, f.code, f.item_name, f.category, f.kind,
       f.qty, f.jm, f.m3, f.lots, f.basis,
       case f.basis when 'jm' then 'jm' when 'm3' then 'm³' else case when lower(f.raw_unit) = 'kpl' then 'kpl' else f.raw_unit end end as unit,
       coalesce(f.amount, 0) as amount,
       f.price as unit_price, f.src as price_source,
       case when f.missing is null then f.amount * f.price end as value,
       f.missing as missing_reason,
       nullif(concat_ws(' · ',
         case when f.product_id is not null and f.src = 'ostohinta' and coalesce(f.kpl, 0) not in (0, 1)
              then 'Pakkauskoko ' || replace(trim_scale(f.kpl)::text, '.', ',') || ' kpl hinnastossa — tarkista, onko ostohinta pakkauksen vai yhden kappaleen hinta' end,
         case when f.src = 'kuutiohinta' and f.kind <> 'lot_length' and f.amount is not null
              then 'm³ laskettu hinnaston aihiomitoista ' || trim_scale(f.aihio_paksuus)::text || ' × ' || trim_scale(f.aihio_leveys)::text || ' mm' end,
         case when f.has_neg then 'Saldo on jossain kohdassa negatiivinen tälle päivälle — tarkista kirjausten päivät' end
       ), '') as warn,
       case
         when f.product_id is not null then 'Hinnasto → tuote ' || coalesce(f.code, '') || ' → ' || case f.src when 'kuutiohinta' then 'Kuutiohinta' else 'Ostohinta' end
         else 'Varasto → Nimikkeet, laadut ja paikat → ' || f.item_name || ' → Ostohinta (' ||
              case f.basis when 'm3' then '€/m³' when 'jm' then '€/jm' else '€/' || case when lower(f.raw_unit) = 'kpl' then 'kpl' else f.raw_unit end end || ')'
       end as fix,
       case when f.product_id is null and f.kind = 'lot_length' then
         coalesce((select jsonb_agg(jsonb_build_object('code', x.code, 'name', x.name, 'price', x.kuutiohinta) order by x.code)
                     from public.products x
                    where x.pricing_model = 'cubic' and coalesce(x.kuutiohinta, 0) > 0
                      and ((x.aihio_leveys = f.width_mm and x.aihio_paksuus = f.thickness_mm)
                        or (x.aihio_leveys = f.thickness_mm and x.aihio_paksuus = f.width_mm))), '[]'::jsonb)
       else '[]'::jsonb end as candidates
  from f
$$;
revoke all on function public.stock_value_lines(date) from public, anon;
grant execute on function public.stock_value_lines(date) to authenticated;

-- ─── 7. Lukitse / avaa ─────────────────────────────────────────────────────
create or replace function public.stock_lock_inventory(p_date date, p_note text default null)
returns jsonb language plpgsql security definer set search_path = public, pg_temp as $$
declare
  v_id uuid := gen_random_uuid();
  v_old uuid;
  v_total numeric; v_items integer; v_missing integer;
begin
  if auth.uid() is null then
    raise exception 'Kirjaudu sisään' using errcode = '42501';
  end if;
  if p_date is null or p_date > public.fi_today() or p_date < date '2020-01-01' then
    raise exception 'Valitse lukittava päivä (ei tulevaisuudessa)' using errcode = '22023';
  end if;
  if p_note is not null and char_length(p_note) > 500 then
    raise exception 'Huomautus on liian pitkä (max 500 merkkiä)' using errcode = '22023';
  end if;
  -- Kukaan ei saa kirjata lukituksen aikana → saldo ja rivit samasta hetkestä
  lock table public.stock_movements in share mode;
  perform pg_advisory_xact_lock(hashtextextended('stock_lock_inventory', 0));

  select id into v_old from public.stock_inventory_locks where lock_date = p_date and status = 'voimassa' for update;

  create temp table _v5_lines on commit drop as
    select row_number() over (order by coalesce(v.category, 'zzz'), v.code nulls last, v.item_name)::integer as line_no, v.*
      from public.stock_value_lines(p_date) v;
  select coalesce(sum(value), 0), count(*), count(*) filter (where missing_reason is not null)
    into v_total, v_items, v_missing from _v5_lines;

  if v_old is not null then
    update public.stock_inventory_locks
       set status = 'korvattu', closed_at = now(), closed_by = auth.uid(),
           close_reason = 'Korvattu uudella lukituksella', replaced_by = v_id
     where id = v_old;
  end if;

  insert into public.stock_inventory_locks (id, lock_date, total_value, item_count, missing_count, valuation, note, created_by)
  values (v_id, p_date, v_total, v_items, v_missing,
          'Viimeisin ostohinta (hinnasto ja varaston nimikkeet lukitushetkellä), alv 0 %',
          nullif(btrim(p_note), ''), auth.uid());

  insert into public.stock_inventory_lock_lines (lock_id, line_no, item_id, product_id, code, item_name, category, kind,
    qty, jm, m3, lots, basis, unit, amount, unit_price, price_source, value, missing_reason, warn)
  select v_id, line_no, item_id, product_id, code, item_name, category, kind,
         qty, jm, m3, lots, basis, unit, amount, unit_price, price_source, value, missing_reason, warn
    from _v5_lines;
  drop table _v5_lines;

  return jsonb_build_object('lock_id', v_id, 'total', v_total, 'items', v_items, 'missing', v_missing, 'replaced', v_old);
end $$;
revoke all on function public.stock_lock_inventory(date, text) from public, anon;
grant execute on function public.stock_lock_inventory(date, text) to authenticated;

create or replace function public.stock_unlock_inventory(p_lock_id uuid, p_reason text)
returns void language plpgsql security definer set search_path = public, pg_temp as $$
declare v_status text;
begin
  if auth.uid() is null then
    raise exception 'Kirjaudu sisään' using errcode = '42501';
  end if;
  if p_reason is null or char_length(btrim(p_reason)) < 3 or char_length(p_reason) > 500 then
    raise exception 'Kirjoita syy lukituksen avaamiselle (3–500 merkkiä)' using errcode = '22023';
  end if;
  select status into v_status from public.stock_inventory_locks where id = p_lock_id for update;
  if v_status is null then
    raise exception 'Lukitusta ei löydy' using errcode = '23514';
  end if;
  if v_status <> 'voimassa' then
    raise exception 'Lukitus ei ole voimassa' using errcode = '23514';
  end if;
  update public.stock_inventory_locks
     set status = 'avattu', closed_at = now(), closed_by = auth.uid(), close_reason = btrim(p_reason)
   where id = p_lock_id;
end $$;
revoke all on function public.stock_unlock_inventory(uuid, text) from public, anon;
grant execute on function public.stock_unlock_inventory(uuid, text) to authenticated;

commit;

-- PERUUTUS: varasto_migraatio_v5_peruutus.sql (testattu PGlitellä: test_v5.mjs ajaa sen lopuksi)
