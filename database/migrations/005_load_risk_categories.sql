-- 005_load_risk_categories.sql
-- Loads the current alert level per sector into risk_categories.
-- risk_score (0-100) = sum of triggered flags: 30 (YoY <= -5%), 30 (3M net < 0),
-- 20 (volatility > 0.5), 20 (YoY >= 10% with positive net flow). Capped at 100.

insert into public.risk_categories (sector_id, alert_level, risk_score, last_updated)
select
  d.id,
  v.alert_level,
  least(100, (
      case when v.exposure_yoy_pct <= -5 then 30 else 0 end
    + case when v.net_loans_3m < 0 then 30 else 0 end
    + case when v.repayment_volatility_12m > 0.5 then 20 else 0 end
    + case when v.exposure_yoy_pct >= 10 and v.net_loans_3m > 0 then 20 else 0 end
  ))::numeric(6,2),
  now()
from public.vw_portfolio_health v
join public.dim_sectors d on d.sector_code = v.sector_code
on conflict (sector_id) do update set
  alert_level  = excluded.alert_level,
  risk_score   = excluded.risk_score,
  last_updated = excluded.last_updated;