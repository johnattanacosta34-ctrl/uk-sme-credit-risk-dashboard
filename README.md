# UK SME Credit Risk & Portfolio Health Dashboard

An analytical dashboard for monitoring credit risk in UK small and medium-sized enterprise (SME) lending. It uses official Bank of England data to measure portfolio exposure, lending flows, amortisation behaviour and sector-level early warning signals.

## Data source

Monthly series from the Bank of England Statistical Interactive Database (January 2021 to August 2026), covering gross lending, repayments, net lending, overdrafts and loan balances for 13 parent sectors and 3 subsectors. All figures are in GBP millions, not seasonally adjusted. No customer-level data is used.

## Architecture

- **Python (Pandas, psycopg):** ETL that validates the raw CSV and loads it into the database.
- **Supabase (PostgreSQL):** data model, analytical view and Row Level Security policies.
- **Power BI:** three-page executive dashboard (Executive Summary, Risk & Performance, Early Warning System).
- **Next.js, Tailwind CSS and shadcn/ui:** companion web application (planned).

## Repository structure