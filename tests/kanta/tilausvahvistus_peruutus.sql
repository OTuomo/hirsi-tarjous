-- PERUUTUS: poistaa tilausvahvistuksen sarakkeet. HUOM: kirjatut sovitut asiat häviävät, ja sivun vanha versio
-- pitää palauttaa ENNEN tätä (uusi tarjous.html lähettää agreed_items-kentän joka tallennuksessa).
begin;
drop trigger if exists quotes_order_confirmed_on_trg on public.quotes;
drop function if exists public.quotes_order_confirmed_on();
alter table public.quotes drop constraint if exists quotes_agreed_items_check;
alter table public.quotes drop column if exists agreed_items;
alter table public.quotes drop column if exists order_confirmed_on;
notify pgrst, 'reload schema';
commit;
