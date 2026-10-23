-- 004_update_alert_rules.sql
-- Updates alert rules: adds materiality threshold (GBP 1,000m) for Critical
-- and detects fast over-indebtedness (exposure growth >= 10% with positive net flow)

create or replace view public.vw_portfolio_health
with (security_invoker = true)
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
    avg(repayments)         as avg_repayments_12m,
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
),
indicators as (
  select
    m.sector_id,
    m.reference_date,
    m.total_outstanding_loans,
    m.exposure_12m_ago,
    100.0 * (m.total_outstanding_loans - m.exposure_12m_ago)
      / nullif(m.exposure_12m_ago, 0)                    as yoy_pct,
    rn.net_loans_3m,
    v.stddev_repayments_12m / nullif(v.avg_repayments_12m, 0) as volatility
  from monthly m
  cross join latest l
  left join volatility v on v.sector_id = m.sector_id
  left join recent_net rn on rn.sector_id = m.sector_id
  where m.reference_date = l.ref_date
)
select
  d.sector_code,
  d.sector_name,
  d.sector_level,
  i.reference_date,
  m.total_outstanding_loans                                       as total_exposure,
  m.loans_excl_overdrafts,
  m.overdrafts_balance,
  round(100.0 * m.overdrafts_balance
        / nullif(m.total_outstanding_loans, 0), 1)                as overdraft_share_pct,
  m.gross_lending,
  m.repayments,
  m.net_loans                                                     as net_loans_month,
  i.net_loans_3m,
  round(i.yoy_pct, 2)                                             as exposure_yoy_pct,
  round(i.volatility, 3)                                          as repayment_volatility_12m,
  case
    when i.yoy_pct <= -5
     and i.net_loans_3m < 0
     and i.total_outstanding_loans >= 1000
      then 'Critical'
    when i.yoy_pct <= -5
      or i.net_loans_3m < 0
      or i.volatility > 0.5
      or (i.yoy_pct >= 10 and i.net_loans_3m > 0)
      then 'Moderate'
    else 'Healthy'
  end                                                             as alert_level
from indicators i
join monthly m on m.sector_id = i.sector_id and m.reference_date = i.reference_date
join public.dim_sectors d on d.id = i.sector_id
order by d.sector_level, d.sector_code;