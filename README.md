# UK SME Credit Risk & Portfolio Health Dashboard

An analytical dashboard for monitoring credit risk in UK small and medium-sized enterprise (SME) lending. It uses official Bank of England data to measure portfolio exposure, lending flows, amortisation behaviour and sector-level early warning signals.

## Dashboard preview

![Executive Summary](docs/executive_summary.png)

The full report (three pages: Executive Summary, Risk & Performance, Early Warning System) is available as a PDF: [UK SME Credit Risk Dashboard (PDF)](docs/UK_SME_Credit_Risk_Dashboard.pdf).

The interactive version is a Power BI report (`powerbi/UK_SME_Credit_Risk_Dashboard.pbix`), which requires Power BI Desktop to open.

## Data source

Monthly series from the Bank of England Statistical Interactive Database (January 2021 to August 2026), covering gross lending, repayments, net lending, overdrafts and loan balances for 13 parent sectors and 3 subsectors. All figures are in GBP millions, not seasonally adjusted. No customer-level data is used.

## Architecture

- **Python (Pandas, psycopg):** ETL that validates the raw CSV and loads it into the database.
- **Supabase (PostgreSQL):** data model, analytical view and Row Level Security policies.
- **Power BI:** three-page executive dashboard (Executive Summary, Risk & Performance, Early Warning System).
- **Next.js, Tailwind CSS and shadcn/ui:** companion web application (planned).

## Repository structure

```
data/raw/          Source CSV from the Bank of England (kept local, not versioned)
database/          SQL migrations: schema, sector seed, analytical view, alert rules
etl/scripts/       Python ingestion and validation scripts
etl/requirements.txt
powerbi/           Power BI report and corporate theme
docs/              Technical documentation
web/               Next.js application (planned)
```

## Alert levels

- **Critical:** exposure down 5% or more year on year, negative 3-month net lending, and exposure of at least £1,000m.
- **Moderate:** exposure down 5% or more, negative 3-month net lending, repayment volatility above 0.5, or exposure growth of 10% or more with positive net lending.
- **Healthy:** none of the above.

## Disclaimer

This project provides portfolio credit risk analysis for monitoring purposes. It does not constitute direct investment advice.