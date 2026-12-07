# Technical Notes

## 1. Rounding differences in sector totals

The Bank of England rounds each sector to the nearest GBP million before publishing. When the 13 parent sectors are added together, the sum can differ from the official "All SMEs" total by a few million (for example, 1,724 vs 1,726 for March 2026 in net loans).

Decision: all portfolio metrics are calculated as the sum of the 13 parent sectors, so the dashboard is internally consistent. The official "All SMEs" total is kept in the database as a reference row (sector_code = 'TOTAL').

## 2. Overdraft and total exposure

Total exposure = loans excluding overdrafts + overdrafts balance. The check against the official total passes within rounding (204,271 vs 204,272 for August 2026).

## 3. Net loans

Net loans are taken from the official "Monthly changes in loans" series, not calculated as gross lending minus repayments. The two can differ because of reclassifications, write-offs and other adjustments (for example, 1,268 official vs 1,134 from gross lending minus repayments for August 2026). The dashboard shows 1,266 because it uses the sum of the 13 parent sectors (see note 1).

## 4. Portfolio ratios

Portfolio ratios (exposure YoY, net loan rate, amortisation ratio, repayment volatility, overdraft share) are computed in `etl/scripts/export_tableau.py` from the summed portfolio series, using the same windows as `vw_portfolio_health` (last 12 months, last 3 months). They are never obtained by adding up sector percentages.

This replaced the first version of the dashboard, built in Power BI, where the table total summed sector values and showed a portfolio YoY of −42.1% and a volatility of 2.23. The correct figures for August 2026 are +3.8% and 0.09.

Net loan rate and amortisation ratio use the prior-month balance as denominator, since lending and repayments in a month act on the balance at its start.

## 5. Data refresh

The dashboard is published on Tableau Public, which reads files rather than a live database connection. To refresh it after a new Bank of England release:

1. Update `data/raw/boe_sme_lending_monthly.csv` and run `etl/scripts/load_boe_data.py`.
2. Run `database/migrations/005_load_risk_categories.sql` to refresh alert levels and risk scores.
3. Run `etl/scripts/export_tableau.py` to rebuild the files in `dashboard/data/`.
4. In Tableau Public, replace the data sources with the new files and republish.

## 6. Alert thresholds

Alert rules are defined in `database/migrations/004_update_alert_rules.sql`. The materiality threshold for Critical (GBP 1,000m) was added so that small sectors with large percentage moves are classified as Moderate rather than Critical. These thresholds are analytical choices, not regulatory standards, and should be reviewed periodically.

## 7. Scope and disclaimer

This model provides portfolio credit risk analysis for monitoring purposes. It does not constitute direct investment advice.
