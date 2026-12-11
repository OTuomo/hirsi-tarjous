-- ═══════════════════════════════════════════════════════════════════════════
-- VARASTO — MIGRAATIO v6:n PERUUTUS (palauttaa v5:n tilan)
-- Nimet jäävät sellaisiksi kuin ne ovat (yhtenäisiksi korjatut nimet eivät palaudu vanhoiksi).
-- ═══════════════════════════════════════════════════════════════════════════
begin;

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

drop trigger products_category_sync_trg on public.products;
create trigger products_category_sync_trg
  after update of category on public.products
  for each row
  when (old.category is distinct from new.category)
  execute function public.products_category_sync();

drop function public.stock_item_name_for(text, text, uuid);

commit;
