"""
Step 7: Google Sheets templates.

Writes CSV tabs to google-sheets/templates/ that import straight into a Google Sheet
(File > Import > Upload > Insert new sheet). Each template is a real slice of the
synthetic pipeline output so the formulas in google-sheets/setup-guide.md have data
to work on. ALL DATA IS SYNTHETIC.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "google-sheets" / "templates"


def load(n, **kw):
    return pd.read_csv(PROC / f"{n}.csv", keep_default_na=False, low_memory=False, **kw)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    start = "2026-09-01"
    pay = load("recon_ar_payment_matches")
    pay = pay[pay.txn_date >= start][["txn_date", "source", "source_txn_id", "payer_name", "gross_amount", "fee", "net_amount", "memo", "invoice_ref"]]
    pay.to_csv(OUT / "01_payments_import.csv", index=False)
    inv = load("recon_ar_invoice_status")
    inv = inv[(inv.invoice_date >= start) & (inv.invoice_status == "Issued") & (inv.invoice_total > 0)][
        ["invoice_number", "invoice_date", "customer_name", "customer_type", "tech_id", "location_id", "invoice_total"]]
    inv.to_csv(OUT / "02_invoice_register.csv", index=False)
    ex = load("stg_expenses")
    ex = ex[(ex.txn_date >= start) & (ex.treatment == "pnl")][["entity_id", "txn_date", "description", "amount", "funding_account", "account_code", "needs_review"]]
    ex.to_csv(OUT / "03_expense_log.csv", index=False)
    acc = load("dim_account")[["account_code", "account_name", "pnl_section"]]
    acc.to_csv(OUT / "00_chart_of_accounts.csv", index=False)
    w = load("pnl_weekly", dtype={"account_code": str}).merge(acc.astype({"account_code": str}), on="account_code")
    w = w[w.week_start >= "2026-06-01"][["entity_id", "week_start", "account_code", "account_name", "pnl_section", "amount"]]
    w.to_csv(OUT / "04_weekly_pnl_data.csv", index=False)
    jp = load("job_profitability")
    jp = jp[jp.invoice_date >= start][["invoice_date", "job_id", "tech_id", "location_id", "appliance", "job_type", "revenue", "parts_cost", "commission", "gross_profit"]]
    jp.to_csv(OUT / "05_job_log.csv", index=False)
    ci = load("recon_bb_creator_invoices")[["creator_invoice_no", "handle", "service_month", "invoice_date", "videos_billed", "videos_published",
                                             "rate_billed", "contract_rate", "commission_billed", "invoice_amount", "amount_paid", "paid_date"]]
    ci.to_csv(OUT / "06_creator_payout_tracker.csv", index=False)
    sb = load("recon_bb_subscriptions")[["vendor", "purpose", "billing_cycle", "next_renewal_date", "current_price", "seats_purchased", "seats_active", "owner_team", "cancel_date"]]
    sb.to_csv(OUT / "07_subscription_tracker.csv", index=False)
    for f in sorted(OUT.glob("*.csv")):
        print(f"  {f.relative_to(ROOT)}  {sum(1 for _ in open(f)) - 1:,} rows")


if __name__ == "__main__":
    main()
