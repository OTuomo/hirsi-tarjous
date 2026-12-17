-- TILAUSVAHVISTUS (17.12.2026): sovitut asiat + tilauksen vahvistuspäivä quotes-tauluun.
-- Vain lisäyksiä: yhtään olemassa olevaa riviä ei muuteta. Voi ajaa uudelleen. Peruutus: tilausvahvistus_peruutus.sql
begin;
set local lock_timeout = '5s';   -- ei jää jonottamaan, jos joku tallentaa juuri nyt

-- [{ "h": "Toimitukseen kuuluu", "out": false, "rows": ["teksti", …] }, …]   null = ei kirjattu mitään
alter table public.quotes add column if not exists agreed_items jsonb;
alter table public.quotes add column if not exists order_confirmed_on date;

alter table public.quotes drop constraint if exists quotes_agreed_items_check;
alter table public.quotes add constraint quotes_agreed_items_check
  check (agreed_items is null or jsonb_typeof(agreed_items) = 'array');

comment on column public.quotes.agreed_items is 'Sovitut asiat (tilausvahvistus): [{h, out, rows[]}]. Voi tulostua asiakkaalle.';
comment on column public.quotes.order_confirmed_on is 'Päivä, jolloin tarjous muuttui ensimmäisen kerran tilaukseksi (triggeri), käsin muokattavissa.';

-- Tilan voi vaihtaa kahdelta sivulta (tarjous.html ja tarjoukset.html) -> päivä asetetaan kannassa.
-- Vain siirtymässä tilaukseksi ja vain jos päivä puuttuu: ensimmäinen päivä säilyy, käsin muutettua ei ylikirjoiteta.
create or replace function public.quotes_order_confirmed_on()
returns trigger language plpgsql security invoker set search_path = '' as $$
begin
  if new.order_confirmed_on is null
     and new.status in ('ORDERED', 'COMPLETED')
     and not new.is_template
     and new.sale_type is distinct from 'myymala'
     and (tg_op = 'INSERT' or coalesce(old.status, '') not in ('ORDERED', 'COMPLETED'))
  then
    new.order_confirmed_on := (now() at time zone 'Europe/Helsinki')::date;
  end if;
  return new;
end $$;

drop trigger if exists quotes_order_confirmed_on_trg on public.quotes;
create trigger quotes_order_confirmed_on_trg
  before insert or update of status on public.quotes
  for each row execute function public.quotes_order_confirmed_on();

notify pgrst, 'reload schema';   -- rajapinta huomaa uudet sarakkeet heti
commit;
