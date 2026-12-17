-- quotes-taulun rakenne oikeasta kannasta 17.12.2026 ennen tilausvahvistus-migraatiota (vain rakenne, ei dataa).
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
create table public.customers (id uuid primary key default gen_random_uuid(), name text);
create table public.quotes (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz default now(),
  customer_id uuid references public.customers(id),
  quote_number text, valid_until date, status text default 'draft', notes text,
  total_net numeric(10,2) default 0, total_vat numeric(10,2) default 0, total_gross numeric(10,2) default 0,
  is_template boolean not null default false, template_name text,
  discount_amount numeric(10,2) default 0, footer_text text, sections_json text, delivery_type text, delivery_week text,
  prod_tuotannossa boolean default false, prod_valmis boolean default false, prod_toimitettu boolean default false,
  packing_list_json text, status_changed_at timestamptz default now(), sale_type text default 'tarjous',
  discount_percent numeric default 0, requires_invoice boolean not null default false, internal_note text,
  extra_discount_percent numeric default 0,
  extra_discount_display text default 'hidden' constraint quotes_extra_discount_display_check check (extra_discount_display = any (array['hidden','percent','amount'])),
  deleted_at timestamptz, source_template_name text, print_template_name boolean not null default false
);
alter table public.quotes enable row level security;
create policy "Authenticated users only" on public.quotes for all to authenticated using (true) with check (true);
grant usage on schema public to anon, authenticated, service_role;
grant all on public.quotes, public.customers to anon, authenticated, service_role;
