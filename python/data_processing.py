"""
Step 1 of the pipeline: standardize raw source exports into clean, typed tables.

Reads data/raw/** (synthetic source-system exports) and writes data/processed/stg_*.csv
and dimension tables. No business rules beyond standardization live here:

* parse each source's own date and currency formats
* standardize payment records from Square, Zelle, Venmo and the cash/check log
  into one payment schema (gross, fee, net, invoice reference)
* extract invoice references from free-text memos
* flag exact duplicate export rows (same Square transaction id)
* categorize bank and card expenses with data/reference/expense_rules.csv and
  flag anything the rules cannot categorize for review

Run:  python python/data_processing.py
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
REF = ROOT / "data" / "reference"

INV_RE = re.compile(r"HCP-(\d{5})(-R)?", re.I)
NUM_RE = re.compile(r"(?:inv(?:oice)?\.?\s*#?\s*|#)(\d{5})\b", re.I)


def money(s: pd.Series) -> pd.Series:
    """'$1,234.56', '-$12.00', '+ $250.00', '- $4.85' -> float"""
    t = s.astype(str).str.replace(r"[\s$,+]", "", regex=True)
    return pd.to_numeric(t, errors="raise").round(2)


def extract_invoice_ref(text: str) -> str:
    if not isinstance(text, str) or not text:
        return ""
    m = INV_RE.search(text)
    if m:
        return f"HCP-{m.group(1)}{(m.group(2) or '').upper()}"
    m = NUM_RE.search(text)
    if m:
        return f"HCP-{m.group(1)}"
    return ""


def norm_name(s: pd.Series) -> pd.Series:
    return s.fillna("").str.upper().str.replace(r"[^A-Z ]", "", regex=True).str.strip()


def save(df: pd.DataFrame, name: str):
    PROC.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROC / f"{name}.csv", index=False)
    print(f"  {name:38s} {len(df):>8,} rows")


# ----------------------------------------------------------------------------- dimensions
def build_dimensions():
    ents = pd.read_csv(RAW / "shared" / "opening_balances.csv")
    ents["business_type"] = ents.entity_id.map({"AR": "Appliance repair (service)", "BB": "Beauty brand (DTC e-commerce)"})
    save(ents[["entity_id", "entity_name", "business_type"]], "dim_entity")
    save(pd.read_csv(REF / "chart_of_accounts.csv"), "dim_account")
    dates = pd.DataFrame({"date": pd.date_range("2024-01-01", "2026-12-31")})
    dates["year"] = dates.date.dt.year
    dates["quarter"] = "Q" + dates.date.dt.quarter.astype(str)
    dates["year_quarter"] = dates.year.astype(str) + "-" + dates.quarter
    dates["month"] = dates.date.dt.to_period("M").dt.to_timestamp()
    dates["month_name"] = dates.date.dt.strftime("%b %Y")
    dates["week_start"] = dates.date - pd.to_timedelta(dates.date.dt.weekday, unit="D")
    dates["iso_week"] = dates.date.dt.strftime("%G-W%V")
    dates["weekday"] = dates.date.dt.day_name()
    dates["is_month_end"] = dates.date.dt.is_month_end
    save(dates, "dim_date")
    save(pd.read_csv(RAW / "appliance_repair" / "locations.csv"), "dim_location")
    save(pd.read_csv(RAW / "appliance_repair" / "technicians.csv"), "dim_technician")
    save(pd.read_csv(RAW / "appliance_repair" / "suppliers.csv"), "dim_supplier")
    save(pd.read_csv(RAW / "appliance_repair" / "customers.csv"), "dim_customer")
    save(pd.read_csv(RAW / "beauty_brand" / "products.csv"), "dim_product")
    save(pd.read_csv(RAW / "beauty_brand" / "creators.csv"), "dim_creator")


# ----------------------------------------------------------------------------- case A
def stage_appliance_repair():
    a = RAW / "appliance_repair"
    inv = pd.read_csv(a / "housecall_pro_jobs_invoices.csv", parse_dates=["invoice_date", "job_date"], keep_default_na=False)
    for c in ["service_fee", "labor_amount", "parts_amount", "discount_amount", "sales_tax", "invoice_total", "parts_cost"]:
        inv[c] = pd.to_numeric(inv[c]).round(2)
    inv["revenue_ex_tax"] = (inv.invoice_total - inv.sales_tax).round(2)
    save(inv, "stg_ar_invoices")

    # ---- Square
    sq = pd.read_csv(a / "square_transactions.csv")
    sq_std = pd.DataFrame({
        "source": "Square",
        "source_txn_id": sq["Transaction ID"],
        "txn_date": pd.to_datetime(sq["Date"], format="%m/%d/%Y"),
        "txn_type": sq["Event Type"],
        "payer_name": sq["Customer Name"],
        "gross_amount": money(sq["Gross Sales"]),
        "fee": -money(sq["Fees"]),
        "memo": sq["Description"],
    })
    sq_std["is_export_duplicate"] = sq_std.duplicated(subset=["source_txn_id"], keep="first")

    # ---- Zelle (bank credits)
    z = pd.read_csv(a / "bank_zelle_credits.csv", keep_default_na=False)
    payer = z.description.str.extract(r"ZELLE FROM (.+?) (?:ON \d\d/\d\d )?REF")[0]
    memo = z.description.str.extract(r"REF # \S+\s*(.*)$")[0].fillna("")
    z_std = pd.DataFrame({"source": "Zelle", "source_txn_id": z.bank_ref, "txn_date": pd.to_datetime(z.posting_date),
                          "txn_type": "Payment", "payer_name": payer.str.title(), "gross_amount": z.amount.round(2),
                          "fee": 0.0, "memo": memo})
    z_std["is_export_duplicate"] = False

    # ---- Venmo
    v = pd.read_csv(a / "venmo_statement.csv", keep_default_na=False)
    v_std = pd.DataFrame({"source": "Venmo", "source_txn_id": v.ID.astype(str), "txn_date": pd.to_datetime(v.Datetime).dt.normalize(),
                          "txn_type": v.Type, "payer_name": v.From, "gross_amount": money(v["Amount (total)"]),
                          "fee": -money(v["Fee (total)"]), "memo": v.Note})
    v_std["is_export_duplicate"] = False

    # ---- Cash & check log
    c = pd.read_csv(a / "cash_check_log.csv", keep_default_na=False, dtype={"check_number": str})
    c_std = pd.DataFrame({"source": c.method, "source_txn_id": ["CL" + str(i + 1).zfill(6) for i in range(len(c))],
                          "txn_date": pd.to_datetime(c.collected_date), "txn_type": "Payment", "payer_name": c.customer,
                          "gross_amount": c.amount_collected.round(2), "fee": 0.0, "memo": c.invoice_ref,
                          "deposit_date": pd.to_datetime(c.deposit_date), "amount_deposited": c.amount_deposited.round(2),
                          "collected_by": c.tech_id})
    c_std["is_export_duplicate"] = False

    pay = pd.concat([sq_std, z_std, v_std, c_std], ignore_index=True)
    pay["net_amount"] = (pay.gross_amount - pay.fee).round(2)
    pay["invoice_ref"] = pay.memo.apply(extract_invoice_ref)
    pay["payer_name_norm"] = norm_name(pay.payer_name)
    pay = pay.sort_values(["txn_date", "source", "source_txn_id"]).reset_index(drop=True)
    pay.insert(0, "payment_id", [f"P{i + 1:06d}" for i in range(len(pay))])
    save(pay, "stg_ar_payments")

    si = pd.read_csv(a / "supplier_invoices.csv", parse_dates=["invoice_date", "due_date"])
    save(si, "stg_ar_supplier_invoices")
    sp = pd.read_csv(a / "supplier_payments.csv", parse_dates=["payment_date"])
    save(sp, "stg_ar_supplier_payments")
    po = pd.read_csv(a / "technician_payouts.csv", parse_dates=["period_start", "period_end", "pay_date"])
    save(po, "stg_ar_technician_payouts")
    return inv, pay


# ----------------------------------------------------------------------------- case B
def stage_beauty_brand():
    b = RAW / "beauty_brand"
    od = pd.read_csv(b / "shopify_tiktok_orders.csv", parse_dates=["order_date"], keep_default_na=False)
    od["net_merch"] = (od.subtotal - od.discount).round(2)
    save(od, "stg_bb_orders")
    ln = pd.read_csv(b / "order_lines.csv")
    ln["line_net"] = (ln.line_gross - ln.line_discount).round(2)
    ln["line_cogs"] = (ln.quantity * ln.unit_cogs).round(2)
    save(ln, "stg_bb_order_lines")
    for name, dates in [("refunds", ["refund_date"]), ("shopify_payouts", ["payout_date"]),
                        ("tiktok_shop_settlements", ["period_start", "period_end", "settlement_date"]),
                        ("content_log", ["produced_date", "published_date"]),
                        ("creator_invoices", ["service_month", "invoice_date"]), ("creator_payments", ["payment_date"]),
                        ("subscriptions", ["start_date", "cancel_date", "next_renewal_date"]),
                        ("subscription_charges", ["charge_date"]),
                        ("inventory_purchase_orders", ["po_date", "deposit_date", "balance_date", "received_date"]),
                        ("3pl_invoices", ["service_month", "invoice_date", "paid_date"])]:
        df = pd.read_csv(b / f"{name}.csv", parse_dates=dates, keep_default_na=False, na_values=[""])
        save(df, f"stg_bb_{name.replace('3pl', 'tpl')}")


# ----------------------------------------------------------------------------- expenses
def categorize_expenses():
    rules = pd.read_csv(REF / "expense_rules.csv").sort_values("priority")
    out = []
    for ent, folder in [("AR", "appliance_repair"), ("BB", "beauty_brand")]:
        e = pd.read_csv(RAW / folder / "bank_card_expenses.csv", parse_dates=["txn_date"])
        e["entity_id"] = ent
        e["account_code"], e["treatment"], e["needs_review"] = "", "", False
        for i, row in e.iterrows():
            hit = None
            for r in rules.itertuples():
                if r.entity_id in ("ALL", ent) and re.search(r.pattern, row.description, re.I):
                    hit = r
                    break
            if hit is None:
                e.at[i, "account_code"], e.at[i, "treatment"], e.at[i, "needs_review"] = "6099", "pnl", True
            else:
                e.at[i, "account_code"], e.at[i, "treatment"] = str(hit.account_code), hit.treatment
        e["is_cash"] = e.account != "Inventory"        # samples / write-offs consume inventory, no cash
        out.append(e)
    ex = pd.concat(out, ignore_index=True)
    ex.insert(0, "expense_id", [f"E{i + 1:06d}" for i in range(len(ex))])
    ex = ex.rename(columns={"account": "funding_account"})
    save(ex, "stg_expenses")
    return ex


def main():
    print("Standardizing raw sources -> data/processed")
    build_dimensions()
    stage_appliance_repair()
    stage_beauty_brand()
    categorize_expenses()


if __name__ == "__main__":
    main()
