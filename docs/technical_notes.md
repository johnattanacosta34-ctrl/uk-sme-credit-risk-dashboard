# Technical Notes

## 1. Rounding differences in sector totals

The Bank of England rounds each sector to the nearest GBP million before publishing. When the 13 parent sectors are added together, the sum can differ from the official "All SMEs" total by a few million (for example, 1,724 vs 1,726 for March 2026 in net loans).

Decision: all portfolio metrics are calculated as the sum of the 13 parent sectors, so the dashboard is internally consistent. The official "All SMEs" total is kept in the database as a reference row (sector_code = 'TOTAL').

## 2. Overdraft and total exposure

Total exposure = loans excluding overdrafts + overdrafts balance. The check against the official total passes within rounding (204,271 vs 204,272 for August 2026).

## 3. Net loans

Net loans are taken from the official "Monthly changes in loans" series, not calculated as gross lending minus repayments. The two can differ because of reclassifications, write-offs and other adjustments (for example, 1,268 official vs 1,134 from gross lending minus repayments for August 2026).

## 4. Measures fixed to the latest month

KPI measures (Total Exposure, Net Flow Current Month, Global Amortization Ratio and Overdraft Change) use ALL() on the date column, so they always report the latest month regardless of slicers or visual selections. The monthly trend charts (Net Loan Rate and the line chart) keep the date context of each point.

## 5. Manual data refresh

The Power BI report imports CSV exports from Supabase, not a live connection. The direct PostgreSQL connection from Power BI Desktop failed with an SSL certificate validation error inside the Windows virtual machine. To refresh the data:

1. Run the ETL script on new Bank of England data (etl/scripts/load_boe_data.py).
2. Export the tables from the Supabase Table Editor as CSV.
3. In Power BI, update the source of each table in Transform data, then Close & Apply.
4. Republish the report.

## 6. Alert thresholds

Alert rules are defined in database/migrations/004_update_alert_rules.sql. The materiality threshold for Critical (GBP 1,000m) was added so that small sectors with large percentage moves are classified as Moderate rather than Critical. These thresholds are analytical choices, not regulatory standards, and should be reviewed periodically.

## 7. Scope and disclaimer

This model provides portfolio credit risk analysis for monitoring purposes. It does not constitute direct investment advice.