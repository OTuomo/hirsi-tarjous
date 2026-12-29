-- ═══════════════════════════════════════════════════════════════════════════
-- VARASTO — MIGRAATIO v8 (2026-12-29): hinnastoon linkitetyn nipun arvo metreistä
-- stock_value_lines() laski nipun, joka on linkitetty €/jm- tai €/m-hintaiseen tuotteeseen, kappaleina (kpl × €/jm).
--   Nyt: metrit × €/jm. Esim. 100 kpl × 4,8 m × 2,44 €/jm = 1 171,20 € (ennen 244 €).
--   Kpl- ja kuutiohintaiset niput ennallaan. Muu yksikkö (esim. m²): lasketaan kappaleina kuten ennen, mutta raporttiin tulee varoitus.
-- Vain funktion sisältö vaihtuu: ei tauluja, ei rivejä, sama kutsu, oikeudet säilyvät (create or replace).
-- Turvatarkistukset samassa transaktiossa (virhe peruu kaiken):
--   1) kannan funktio on se, jonka päälle tämä on tehty  2) minkään muun rivin arvo ei muutu.
-- AJETAAN VASTA INVENTAARION LUKITUKSEN JÄLKEEN, Tomin luvalla. Ennen ajoa pg_dump.
-- Peruutus: varasto_migraatio_v8_peruutus.sql (testattu PGlitellä, test_v8.mjs).
-- ═══════════════════════════════════════════════════════════════════════════
begin;
do $chk$
begin
  if (select md5(prosrc) from pg_proc where oid = 'public.stock_value_lines(date)'::regprocedure) <> 'b74f0562e4cb42ed77e69377757a527c' then
    raise exception 'v8 keskeytetty: stock_value_lines on muuttunut (tai v8 on jo ajettu). Tarkista funktio ennen ajoa.';
  end if;
end $chk$;
create temp table _v8_ennen on commit drop as select * from public.stock_value_lines(null);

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
             case when b.kind in ('length_piece', 'lot_length') and lower(btrim(coalesce(b.p_unit, ''))) in ('jm', 'm') then 'jm' else 'kpl' end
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
         case when f.kind = 'lot_length' and f.src = 'ostohinta' and f.basis = 'kpl' and lower(f.raw_unit) <> 'kpl'
              then 'Nippu laskettu kappaleina, mutta ostohinta on €/' || f.raw_unit || ' — tarkista arvo' end,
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

do $chk$
declare v_n integer;
begin
  select count(*) into v_n
    from _v8_ennen e full join public.stock_value_lines(null) u on u.item_id = e.item_id
   where not (coalesce(u.kind, e.kind) = 'lot_length' and coalesce(u.product_id, e.product_id) is not null)
     and to_jsonb(e) is distinct from to_jsonb(u);
  if v_n > 0 then raise exception 'v8 keskeytetty: % muun rivin arvo muuttuisi', v_n; end if;
end $chk$;
commit;
