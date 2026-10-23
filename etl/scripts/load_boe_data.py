"""Load Bank of England SME lending data into Supabase (public.fact_sme_loans)."""
import csv
import os
from datetime import datetime
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ETL_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = PROJECT_ROOT / "data" / "raw" / "boe_sme_lending_monthly.csv"

# Column positions of the national totals (index 0 is the Date column)
TOTAL_COLS = {
    "gross_lending": 1,
    "repayments": 2,
    "loans_excl_overdrafts": 3,
    "overdrafts_balance": 4,
    "total_outstanding_loans": 5,
    "net_loans": 6,
}

# Start column of each 16-sector block; sector k is at start + k
BLOCK_START = {
    "repayments": 7,
    "gross_lending": 23,
    "net_loans": 39,
    "overdrafts_balance": 55,
    "loans_excl_overdrafts": 71,
    "total_outstanding_loans": 87,
}

# The 16 sectors in the same order as the CSV columns
SECTORS_IN_CSV_ORDER = [
    "AGRICULTURE", "MINING", "MANUFACTURING", "UTILITIES",
    "CONSTRUCTION", "DEVELOPMENT_OF_BUILDINGS", "WHOLESALE_RETAIL", "HOTELS_RESTAURANTS",
    "TRANSPORT_COMMUNICATION", "REAL_ESTATE_PROF_SERVICES", "BUY_SELL_RENT_REAL_ESTATE",
    "REAL_ESTATE_FEE_CONTRACT", "PUBLIC_ADMIN_DEFENCE", "EDUCATION",
    "HEALTH_SOCIAL_WORK", "RECREATIONAL_PERSONAL",
]

# Subsectors sit inside a parent sector and are not added to the top-level total
SUBSECTORS = {"DEVELOPMENT_OF_BUILDINGS", "BUY_SELL_RENT_REAL_ESTATE", "REAL_ESTATE_FEE_CONTRACT"}


def to_num(value):
    return float(value.strip().replace(",", ""))


def read_rows():
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if r and r[0].strip()]
    return rows[1:]  # skip header


def run_sanity_checks(rows):
    """Sector identity (overdrafts + loans = total) and top-level total check."""
    top_level_idx = [
        SECTORS_IN_CSV_ORDER.index(c) for c in SECTORS_IN_CSV_ORDER if c not in SUBSECTORS
    ]
    errors = 0
    for r in rows:
        date = r[0]
        for k, code in enumerate(SECTORS_IN_CSV_ORDER):
            over = to_num(r[BLOCK_START["overdrafts_balance"] + k])
            excl = to_num(r[BLOCK_START["loans_excl_overdrafts"] + k])
            total = to_num(r[BLOCK_START["total_outstanding_loans"] + k])
            if abs(over + excl - total) > 2:
                errors += 1
                print(f"Sector mismatch {date} {code}")
        s = sum(to_num(r[BLOCK_START["total_outstanding_loans"] + k]) for k in top_level_idx)
        if abs(s - to_num(r[TOTAL_COLS["total_outstanding_loans"]])) > 26:
            errors += 1
            print(f"Top-level total mismatch {date}")
    if errors:
        raise SystemExit(f"Sanity checks failed: {errors} issues. Nothing was loaded.")
    print(f"Sanity checks passed for {len(rows)} months")


def build_records(rows):
    """Return a list of (sector_code, reference_date, metrics_dict)."""
    records = []
    for r in rows:
        ref = datetime.strptime(r[0].strip(), "%d %b %y").date()
        totals = {m: to_num(r[c]) for m, c in TOTAL_COLS.items()}
        records.append(("TOTAL", ref, totals))
        for k, code in enumerate(SECTORS_IN_CSV_ORDER):
            metrics = {m: to_num(r[start + k]) for m, start in BLOCK_START.items()}
            records.append((code, ref, metrics))
    return records


def main():
    load_dotenv(ETL_DIR / ".env")
    rows = read_rows()
    run_sanity_checks(rows)
    records = build_records(rows)

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute("select sector_code, id from public.dim_sectors")
            sector_ids = dict(cur.fetchall())

            missing = {c for c, _, _ in records if c not in sector_ids}
            if missing:
                raise SystemExit(f"Sector codes not found in dim_sectors: {sorted(missing)}")

            # Each value is taken by its name, so the order can never be mixed up
            params = [
                (
                    sector_ids[code], ref,
                    m["gross_lending"], m["repayments"], m["net_loans"],
                    m["overdrafts_balance"], m["loans_excl_overdrafts"],
                    m["total_outstanding_loans"],
                )
                for code, ref, m in records
            ]

            cur.executemany(
                """
                insert into public.fact_sme_loans (
                    sector_id, reference_date, gross_lending, repayments, net_loans,
                    overdrafts_balance, loans_excl_overdrafts, total_outstanding_loans
                ) values (%s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (sector_id, reference_date) do update set
                    gross_lending = excluded.gross_lending,
                    repayments = excluded.repayments,
                    net_loans = excluded.net_loans,
                    overdrafts_balance = excluded.overdrafts_balance,
                    loans_excl_overdrafts = excluded.loans_excl_overdrafts,
                    total_outstanding_loans = excluded.total_outstanding_loans
                """,
                params,
            )
        conn.commit()

    print(f"Loaded {len(params)} rows ({len(rows)} months x 17 sectors)")


if __name__ == "__main__":
    main()