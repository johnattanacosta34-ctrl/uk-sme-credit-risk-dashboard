"""
Builds the CSV files for the Tableau dashboard from Supabase.

Portfolio figures are the sum of the 13 parent sectors (see docs/technical_notes.md),
so they always match the sector rows. Portfolio ratios are recomputed from those
sums, never added up across sectors.
"""
import os
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

ETL_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dashboard" / "data"
METRICS = ["gross_lending", "repayments", "net_loans", "overdrafts_balance",
           "loans_excl_overdrafts", "total_outstanding_loans"]
ALERTS = ["Critical", "Moderate", "Healthy"]


def query(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        cols = [d.name for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


def load(conn):
    f = query(conn, """
        select d.sector_code, d.sector_name, f.reference_date, f.gross_lending,
               f.repayments, f.net_loans, f.overdrafts_balance,
               f.loans_excl_overdrafts, f.total_outstanding_loans
        from public.fact_sme_loans f
        join public.dim_sectors d on d.id = f.sector_id
        where d.sector_level = 'Parent'""")
    f[METRICS] = f[METRICS].astype(float)
    f["reference_date"] = pd.to_datetime(f["reference_date"])

    health = query(conn, """
        select v.sector_code, v.alert_level, v.exposure_yoy_pct, v.net_loans_3m,
               v.repayment_volatility_12m, v.overdraft_share_pct, r.risk_score
        from public.vw_portfolio_health v
        join public.dim_sectors d on d.sector_code = v.sector_code
        left join public.risk_categories r on r.sector_id = d.id
        where v.sector_level = 'Parent'""")
    num = ["exposure_yoy_pct", "net_loans_3m", "repayment_volatility_12m",
           "overdraft_share_pct", "risk_score"]
    health[num] = health[num].astype(float)
    return f, health


def add_derived(df):
    df = df.sort_values("reference_date").copy()
    prev = df["total_outstanding_loans"].shift(1)
    df["net_loan_rate"] = df["net_loans"] / prev
    df["amortisation_ratio"] = df["repayments"] / prev
    df["gross_3m"] = df["gross_lending"].rolling(3).mean()
    df["repay_3m"] = df["repayments"].rolling(3).mean()
    df["overdraft_change"] = df["overdrafts_balance"].diff()
    return df


def portfolio_latest(p):
    # same windows as vw_portfolio_health: last 12 and last 3 months
    p = p.sort_values("reference_date")
    exp = p["total_outstanding_loans"]
    rep12 = p["repayments"].iloc[-12:]
    return {
        "exposure_yoy_pct": 100 * (exp.iloc[-1] / exp.iloc[-13] - 1),
        "net_loans_3m": p["net_loans"].iloc[-3:].sum(),
        "repayment_volatility_12m": rep12.std() / rep12.mean(),
        "overdraft_share_pct": 100 * p["overdrafts_balance"].iloc[-1] / exp.iloc[-1],
        "alert_level": "Portfolio",
        "risk_score": None,
    }


def main():
    load_dotenv(ETL_DIR / ".env")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        f, health = load(conn)

    port = f.groupby("reference_date", as_index=False)[METRICS].sum()
    port["sector_code"] = "PORTFOLIO"
    port["sector_name"] = "All SMEs (13 sectors)"
    both = pd.concat([f, port], ignore_index=True)
    monthly = pd.concat([add_derived(g) for _, g in both.groupby("sector_code")],
                        ignore_index=True)
    monthly["is_portfolio"] = monthly["sector_code"] == "PORTFOLIO"

    last = monthly["reference_date"].max()
    lat = monthly[monthly["reference_date"] == last].copy()
    p_row = portfolio_latest(monthly[monthly["is_portfolio"]])
    health = pd.concat([health, pd.DataFrame([{"sector_code": "PORTFOLIO", **p_row}])],
                       ignore_index=True)
    lat = lat.merge(health, on="sector_code", how="left")

    OUT.mkdir(parents=True, exist_ok=True)

    pd.DataFrame({
        "Date": monthly["reference_date"].dt.date,
        "Year": monthly["reference_date"].dt.year,
        "Sector Code": monthly["sector_code"],
        "Sector": monthly["sector_name"],
        "Is Portfolio": monthly["is_portfolio"],
        "Gross Lending": monthly["gross_lending"],
        "Repayments": monthly["repayments"],
        "Net Lending": monthly["net_loans"],
        "Overdrafts": monthly["overdrafts_balance"],
        "Loans excl Overdrafts": monthly["loans_excl_overdrafts"],
        "Total Exposure": monthly["total_outstanding_loans"],
        "Overdraft Change": monthly["overdraft_change"],
        "Net Loan Rate": monthly["net_loan_rate"],
        "Amortisation Ratio": monthly["amortisation_ratio"],
        "Gross Lending 3M Avg": monthly["gross_3m"],
        "Repayments 3M Avg": monthly["repay_3m"],
    }).to_csv(OUT / "tableau_monthly.csv", index=False)

    pd.DataFrame({
        "Sector Code": lat["sector_code"],
        "Sector": lat["sector_name"],
        "Is Portfolio": lat["is_portfolio"],
        "Date": lat["reference_date"].dt.date,
        "Total Exposure": lat["total_outstanding_loans"],
        "Overdrafts": lat["overdrafts_balance"],
        "Overdraft Share": lat["overdraft_share_pct"] / 100,
        "Overdraft Change": lat["overdraft_change"],
        "Net Lending": lat["net_loans"],
        "Net Lending 3M": lat["net_loans_3m"],
        "Exposure YoY": lat["exposure_yoy_pct"] / 100,
        "Repayment Volatility": lat["repayment_volatility_12m"],
        "Net Loan Rate": lat["net_loan_rate"],
        "Alert Level": lat["alert_level"],
        "Risk Score": lat["risk_score"],
    }).to_csv(OUT / "tableau_sector_latest.csv", index=False)

    counts = (lat.loc[~lat["is_portfolio"], "alert_level"].value_counts()
                 .reindex(ALERTS, fill_value=0))
    pd.DataFrame({"Alert Level": ALERTS, "Sectors": counts.values,
                  "Sort": [1, 2, 3]}).to_csv(OUT / "tableau_alert_counts.csv", index=False)

    p = lat[lat["is_portfolio"]].iloc[0]
    print(f"Latest month: {last.date()} | sectors: {int((~lat['is_portfolio']).sum())}")
    print(f"Portfolio exposure: £{p['total_outstanding_loans']:,.0f}m")
    print(f"Net lending (latest month): £{p['net_loans']:,.0f}m")
    print(f"Amortisation ratio: {100 * p['amortisation_ratio']:.2f}%")
    print(f"Portfolio exposure YoY: {p['exposure_yoy_pct']:.2f}%")
    print(f"Portfolio repayment volatility: {p['repayment_volatility_12m']:.3f}")
    print("Alert counts:", dict(zip(ALERTS, counts.values)))
    print(f"Saved 3 files to {OUT}")


if __name__ == "__main__":
    main()