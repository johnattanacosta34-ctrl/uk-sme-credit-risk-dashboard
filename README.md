# UK SME Credit Risk & Portfolio Health Dashboard

Portfolio-level credit monitoring of UK small and medium-sized enterprise (SME) lending, built on official Bank of England data. The dashboard tracks exposure, lending flows and amortisation across 13 sectors and flags sectors that need closer monitoring with a rule-based early warning system.

**[▶ Open the live dashboard on Tableau Public](https://public.tableau.com/app/profile/johnattan.acosta/viz/UKSMECreditRiskPortfolioHealthDashboard/ExecutiveSummary)**

---

## Key findings (August 2026)

| | Finding |
|---|---|
| **£204.3bn** | Total SME loan exposure, up **3.8%** year on year. |
| **51%** | of all exposure sits in one sector: real estate & professional services (£104.8bn). The next largest, agriculture, is £16.2bn. |
| **2025** | The turning point. Net lending was negative in most months of 2022–2024 as SMEs paid down debt; it has been consistently positive since spring 2025, and gross lending has exceeded repayments since mid-2025. |
| **0 / 5 / 8** | Sectors rated Critical / Moderate / Healthy. The five on watch hold £23.1bn (11% of the book). |
| **−44.1%** | Public administration: the sharpest annual decline and the most volatile repayments (0.51), but below the £1bn materiality threshold, so Moderate rather than Critical. |
| **+£64m** | Monthly rise in real estate overdrafts, the largest of any sector: an early liquidity signal in the portfolio's biggest exposure. |

## Dashboard

| Page | Content |
|---|---|
| **1. Executive Summary** | Total exposure, net lending, amortisation ratio and exposure growth; gross lending vs repayments (3-month average); debt concentration by sector |
| **2. Risk & Performance** | Monthly net loan rate (portfolio or any sector); overdraft change vs exposure; sector overview with a correctly computed portfolio row |
| **3. Early Warning System** | Sectors by alert level; drill-down table sorted by risk score; alert rules and sector recommendations |

![Executive Summary](docs/images/page1_executive_summary.png)
![Risk & Performance](docs/images/page2_risk_performance.png)
![Early Warning System](docs/images/page3_early_warning.png)

---

## Architecture

```mermaid
flowchart LR
    A[Bank of England<br/>102 monthly series] --> B[load_boe_data.py<br/>validation + upsert]
    B --> C[(Supabase<br/>PostgreSQL + RLS)]
    C --> D[vw_portfolio_health<br/>alerts & risk score]
    C --> E[export_tableau.py<br/>portfolio ratios]
    D --> E
    E --> F[Tableau Public<br/>dashboard]
```

## Data source

Bank of England Statistical Interactive Database, monthly, **January 2021 to August 2026**, GBP millions, not seasonally adjusted. Lending by UK monetary financial institutions to SMEs, in sterling and all foreign currencies. No borrower-level data is used.

| Series | Codes |
|---|---|
| All SMEs: gross lending, repayments, loans excl. overdrafts, overdrafts, total outstanding, net lending | `RPMZ8Y2`, `RPMZ8Y5`, `RPMZ8YB`, `RPMZ8YE`, `RPMZ8YH`, `RPMZ8YN` |
| Repayments by sector (16) | `RPMZK3K` – `RPMZK4V` |
| Gross lending by sector (16) | `RPMZK4Y` – `RPMZK6B` |
| Net lending by sector (16) | `RPMZKC7` – `RPMZKH2` |
| Overdrafts by sector (16) | `RPMZKH5` – `RPMZKLO` |
| Loans excl. overdrafts by sector (16) | `RPMZKM4` – `RPMZKR4` |
| Total outstanding by sector (16) | `RPMZKR7` – `RPMZKX4` |

The 16 sector columns are 13 parent sectors plus 3 subsectors (development of buildings; buying, selling and renting of real estate; real estate on a fee or contract basis). Subsectors are stored but never added to totals.

## Metrics

| Metric | Definition |
|---|---|
| **Total exposure** | Loans excluding overdrafts + overdraft balances |
| **Net lending** | Official Bank of England monthly change series (not gross lending minus repayments, which ignores write-offs and reclassifications) |
| **Net loan rate** | Net lending ÷ prior-month exposure |
| **Amortisation ratio** | Repayments ÷ prior-month exposure |
| **Exposure YoY** | Change in exposure versus 12 months earlier |
| **Repayment volatility** | Coefficient of variation (std ÷ mean) of monthly repayments over the last 12 months |
| **Risk score (0–100)** | Sum of triggered flags: 30 (YoY ≤ −5%), 30 (3-month net lending < 0), 20 (volatility > 0.5), 20 (YoY ≥ +10% with positive net lending) |

**Portfolio figures** are the sum of the 13 parent sectors, so they always reconcile with the sector rows. Portfolio ratios are recomputed from those sums in Python, never added up across sectors (an earlier Power BI version summed sector percentages and showed a meaningless −42% portfolio YoY).

## Alert rules

| Level | Rule |
|---|---|
| **Critical** | Exposure down ≥ 5% YoY **and** negative 3-month net lending **and** exposure ≥ £1,000m |
| **Moderate** | Any of: exposure down ≥ 5% YoY, negative 3-month net lending, repayment volatility > 0.5, or exposure up ≥ 10% YoY with positive net lending (fast growth can signal rising leverage) |
| **Healthy** | None of the above |

The £1,000m materiality threshold stops small sectors with large percentage swings from being labelled Critical. All thresholds are analytical choices, not regulatory standards.

## Data model (Supabase / PostgreSQL)

| Object | Description |
|---|---|
| `dim_sectors` | All SMEs total, 13 parent sectors and 3 subsectors (self-referencing parent key) |
| `fact_sme_loans` | One row per sector and month, unique on (sector, month) |
| `risk_categories` | Current alert level and risk score per sector |
| `vw_portfolio_health` | Latest-month exposure, YoY, 3-month net lending, volatility and alert level |

Row-level security is enabled on every table (read-only for authenticated users); the view uses `security_invoker` so the caller's permissions apply. Migrations run in order: `004` replaces the view created in `003` with the materiality threshold and the fast-growth rule.

## Data quality checks

The ETL refuses to load anything if a check fails:

- **Sector identity:** overdrafts + loans excl. overdrafts = total outstanding, for every sector and month (tolerance £2m for rounding).
- **Top-level reconciliation:** the 13 parent sectors add up to the official All SMEs total (tolerance £26m, since each published figure is rounded to the nearest million).
- **Unknown sectors:** every sector code must exist in `dim_sectors` before loading.

Loads are idempotent (upsert on sector and month), so the script can be re-run after each monthly release. See `docs/technical_notes.md` for rounding and definition details.

## Repository structure

```
├── database/migrations/
│   ├── 001_create_schema.sql        # tables + row-level security
│   ├── 002_seed_sectors.sql         # sector hierarchy
│   ├── 003_create_view.sql          # first version of vw_portfolio_health
│   ├── 004_update_alert_rules.sql   # current view: materiality + fast-growth rule
│   └── 005_load_risk_categories.sql # alert level and risk score per sector
├── etl/
│   ├── scripts/
│   │   ├── load_boe_data.py         # validate and load the BoE CSV
│   │   └── export_tableau.py        # build the dashboard data files
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   ├── technical_notes.md
│   └── images/
└── .gitignore
```

## How to reproduce

1. **Download the data.** Export the series listed above from the [Bank of England database](https://www.bankofengland.co.uk/boeapps/database/) as one monthly CSV, in the column order shown, and save it as `data/raw/boe_sme_lending_monthly.csv`.

2. **Set up the environment.**
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r etl/requirements.txt
   cp etl/.env.example etl/.env   # add your Supabase connection string
   ```

3. **Create the database.** In the Supabase SQL editor, run migrations `001` to `004`.

4. **Load, classify and export.**
   ```bash
   python etl/scripts/load_boe_data.py
   ```
   Run migration `005` to refresh the alert levels, then:
   ```bash
   python etl/scripts/export_tableau.py
   ```
   The files in `dashboard/data/` are the data sources of the Tableau workbook.

## Limitations

- **Aggregate data.** Sector-level flows, not borrower data, so there are no default probabilities, loss rates or arrears. The alerts are portfolio monitoring signals, not credit ratings.
- **Not seasonally adjusted.** Monthly flows are noisy; the dashboard uses 3-month averages and year-on-year comparisons to reduce this.
- **Snapshot alerts.** Alert levels describe the latest month; they are not back-tested against later outcomes.
- **Simple risk score.** An additive count of flags, useful for ranking, not a calibrated model.

This project is portfolio credit risk analysis for monitoring purposes. It does not constitute investment advice.

## Tech stack

Python (pandas, psycopg) · PostgreSQL on Supabase (row-level security, views, migrations) · Tableau Public · Bank of England Statistical Interactive Database

## Author

**Johnattan Acosta**, Financial Data Analyst · London
