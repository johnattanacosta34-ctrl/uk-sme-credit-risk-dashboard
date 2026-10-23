-- 001_create_schema.sql
-- Core data model for UK SME Credit Risk & Portfolio Health Dashboard
-- Units: GBP millions, as published by the Bank of England

-- 1. Sector dimension (includes one 'Total' row for all SMEs)
create table if not exists public.dim_sectors (
  id               smallint generated always as identity primary key,
  sector_code      text not null unique,
  sector_name      text not null,
  sector_level     text not null check (sector_level in ('Total', 'Parent', 'Subsector')),
  parent_sector_id smallint references public.dim_sectors (id)
);

-- 2. Monthly SME lending facts (one row per sector per month)
create table if not exists public.fact_sme_loans (
  id                      bigint generated always as identity primary key,
  sector_id               smallint not null references public.dim_sectors (id),
  reference_date          date not null,
  gross_lending           numeric(14,1) not null,
  repayments              numeric(14,1) not null,
  net_loans               numeric(14,1) not null,
  overdrafts_balance      numeric(14,1) not null,
  loans_excl_overdrafts   numeric(14,1) not null,
  total_outstanding_loans numeric(14,1) not null,
  constraint uq_fact_sector_month unique (sector_id, reference_date)
);

-- 3. Risk classification per sector (current status)
create table if not exists public.risk_categories (
  id           bigint generated always as identity primary key,
  sector_id    smallint not null unique references public.dim_sectors (id),
  alert_level  text not null check (alert_level in ('Critical', 'Moderate', 'Healthy')),
  risk_score   numeric(6,2),
  last_updated timestamptz not null default now()
);

-- 4. Row Level Security: only authenticated users can read; writes go through the ETL
alter table public.dim_sectors enable row level security;
alter table public.fact_sme_loans enable row level security;
alter table public.risk_categories enable row level security;

create policy "Authenticated users can read sectors"
  on public.dim_sectors for select to authenticated using (true);

create policy "Authenticated users can read loans"
  on public.fact_sme_loans for select to authenticated using (true);

create policy "Authenticated users can read risk categories"
  on public.risk_categories for select to authenticated using (true);