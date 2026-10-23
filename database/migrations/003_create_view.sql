-- 003_create_view.sql
-- Analytical view: portfolio exposure, trends, volatility and alert level per sector
-- Uses the latest available month (Aug 2026 at load time)

create or replace view public.vw_portfolio_health
with (security_invoker = true)  -- applies the RLS policies of the calling user
as
with latest as (
  select max(reference_date) as ref_date from public.fact_sme_loans
),
monthly as (
  select
    f.sector_id,
    f.reference_date,
    f.gross_lending,
    f.repayments,
    f.net_loans,
    f.overdrafts_balance,
    f.loans_excl_overdrafts,
    f.total_outstanding_loans,
    lag(f.total_outstanding_loans, 12) over (
      partition by f.sector_id order by f.reference_date
    ) as exposure_12m_ago
  from public.fact_sme_loans f
),
last_12m as (
  select m.*
  from monthly m
  cross join latest l
  where m.reference_date >  l.ref_date - interval '12 months'
    and m.reference_date <= l.ref_date
),
volatility as (
  select
    sector_id,
    avg(repayments)        as avg_repayments_12m,
    stddev_samp(repayments) as stddev_repayments_12m
  from last_12m
  group by sector_id
),
recent_net as (
  select
    m.sector_id,
    sum(m.net_loans) as net_loans_3m
  from monthly m
  cross join latest l
  where m.reference_date >  l.ref_date - interval '3 months'
    and m.reference_date <= l.ref_date
  group by m.sector_id
)
select
  d.sector_code,
  d.sector_name,
  d.sector_level,
  m.reference_date,
  m.total_outstanding_loans                                       as total_exposure,
  m.loans_excl_overdrafts,
  m.overdrafts_balance,
  round(100.0 * m.overdrafts_balance
        / nullif(m.total_outstanding_loans, 0), 1)                as overdraft_share_pct,
  m.gross_lending,
  m.repayments,
  m.net_loans                                                     as net_loans_month,
  rn.net_loans_3m,
  round(100.0 * (m.total_outstanding_loans - m.exposure_12m_ago)
        / nullif(m.exposure_12m_ago, 0), 2)                       as exposure_yoy_pct,
  round(v.stddev_repayments_12m
        / nullif(v.avg_repayments_12m, 0), 3)                     as repayment_volatility_12m,
  case
    when (100.0 * (m.total_outstanding_loans - m.exposure_12m_ago)
          / nullif(m.exposure_12m_ago, 0)) <= -5
     and rn.net_loans_3m < 0
      then 'Critical'
    when (100.0 * (m.total_outstanding_loans - m.exposure_12m_ago)
          / nullif(m.exposure_12m_ago, 0)) <= -5
      or rn.net_loans_3m < 0
      or (v.stddev_repayments_12m / nullif(v.avg_repayments_12m, 0)) > 0.5
      then 'Moderate'
    else 'Healthy'
  end                                                             as alert_level
from monthly m
cross join latest l
join public.dim_sectors d on d.id = m.sector_id
left join volatility v on v.sector_id = m.sector_id
left join recent_net rn on rn.sector_id = m.sector_id
where m.reference_date = l.ref_date
order by d.sector_level, d.sector_code;