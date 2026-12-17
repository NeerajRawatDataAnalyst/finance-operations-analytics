"""
Step 3 of the pipeline: build the financial model from standardized + reconciled data.

Outputs (data/processed/):
  fact_gl.csv                accrual-basis P&L postings, one row per posting
  fact_cash.csv              direct-method cash movements
  fact_budget.csv            FY2025 / FY2026 budget (prior-year actual x growth assumptions)
  pnl_monthly.csv            entity x month x account
  pnl_weekly.csv             entity x week x account (fixed monthly costs pro-rated by day)
  balances_monthly.csv       month-end cash, receivables, inventory, payables, equity proof
  kpi_monthly.csv            headline KPIs per entity per month
  job_profitability.csv      one row per appliance repair job
  technician_monthly.csv     technician scorecard
  location_monthly.csv       location P&L with documented allocations
  product_monthly.csv        product-level P&L (beauty brand)
  creator_monthly.csv        creator performance, cost and attributed profit

Definitions live in docs/financial-kpis.md; SQL in sql/ re-computes the same numbers
and tests/ assert they agree.

Run:  python python/build_financials.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
REF = ROOT / "data" / "reference"
AS_OF = pd.Timestamp("2026-11-30")
MONTHS = pd.date_range("2024-01-01", "2026-11-01", freq="MS")


def load(name, **kw):
    return pd.read_csv(PROC / f"{name}.csv", keep_default_na=False, na_values=[""], **kw)


def save(df, name):
    df.to_csv(PROC / f"{name}.csv", index=False)
    print(f"  {name:38s} {len(df):>8,} rows")


def gl_rows(df, entity, date_col, account, amount, source, id_col, **dims):
    out = pd.DataFrame({"entity_id": entity, "posting_date": pd.to_datetime(df[date_col]).values, "account_code": account,
                        "amount": np.round(np.asarray(amount, dtype=float), 2), "source": source, "source_id": df[id_col].values})
    for k, v in dims.items():
        out[k] = df[v].values if isinstance(v, str) and v in df.columns else v
    return out[out.amount != 0]


# ============================================================================ GL
def build_gl():
    tech = load("dim_technician")
    pct = dict(zip(tech.tech_id, tech.commission_pct))
    inv = load("recon_ar_invoice_status", parse_dates=["invoice_date", "write_off_date"])
    live = inv[inv.invoice_status == "Issued"].copy()
    live["commission"] = np.where(live.job_type == "Warranty Callback", 0.0,
                                  (live.service_fee + live.labor_amount - live.discount_amount) * live.tech_id.map(pct)).round(2)
    d = dict(location_id="location_id", tech_id="tech_id")
    parts = [
        gl_rows(live, "AR", "invoice_date", "4000", live.labor_amount, "Housecall Pro", "invoice_number", **d),
        gl_rows(live, "AR", "invoice_date", "4010", live.service_fee, "Housecall Pro", "invoice_number", **d),
        gl_rows(live, "AR", "invoice_date", "4020", live.parts_amount, "Housecall Pro", "invoice_number", **d),
        gl_rows(live, "AR", "invoice_date", "4090", -live.discount_amount, "Housecall Pro", "invoice_number", **d),
        gl_rows(live, "AR", "invoice_date", "5000", -live.parts_cost, "Housecall Pro", "invoice_number", **d),
        gl_rows(live, "AR", "invoice_date", "5010", -live.commission, "Commission plan", "invoice_number", **d),
    ]
    si = load("stg_ar_supplier_invoices", parse_dates=["invoice_date"])
    parts.append(gl_rows(si, "AR", "invoice_date", "5000", -si.freight, "Supplier freight", "supplier_invoice_no", location_id="location_id"))
    wo = live[live.write_off_amount > 0]
    parts.append(gl_rows(wo, "AR", "write_off_date", "6095", -wo.write_off_amount, "AR write-off", "invoice_number", **d))
    pay = load("recon_ar_payment_matches", parse_dates=["txn_date", "deposit_date"])
    pay = pay[pay.match_status != "Duplicate export row - excluded"]
    lk = live.set_index("invoice_number")[["location_id", "tech_id"]]
    pay = pay.join(lk, on="matched_invoice")
    fees = pay[pay.fee > 0]
    parts.append(gl_rows(fees, "AR", "txn_date", "5120", -fees.fee, fees.source.values, "payment_id", **d))
    rf = pay[pay.match_status == "Refund"]
    parts.append(gl_rows(rf, "AR", "txn_date", "4095", rf.gross_amount, "Square refund", "payment_id", **d))
    short = pay[(pay.source == "Cash") & (pay.amount_deposited < pay.gross_amount - 0.005)]
    parts.append(gl_rows(short, "AR", "deposit_date", "6099", -(short.gross_amount - short.amount_deposited), "Cash over/short", "payment_id", **d))

    # ---- beauty brand
    od = load("stg_bb_orders", parse_dates=["order_date"])
    od["attributed_creator_id"] = od.attributed_creator_id.fillna("")
    ln = load("stg_bb_order_lines").merge(od[["order_id", "order_date", "channel", "attributed_creator_id"]], on="order_id")
    dl = dict(channel="channel", product_sku="sku", creator_id="attributed_creator_id")
    parts += [
        gl_rows(ln, "BB", "order_date", "4100", ln.line_gross, "Orders", "order_id", **dl),
        gl_rows(ln, "BB", "order_date", "4190", -ln.line_discount, "Orders", "order_id", **dl),
        gl_rows(ln, "BB", "order_date", "5100", -ln.line_cogs, "Orders", "order_id", **dl),
    ]
    do = dict(channel="channel", creator_id="attributed_creator_id")
    parts.append(gl_rows(od, "BB", "order_date", "4110", od.shipping, "Orders", "order_id", **do))
    fee = np.where(od.channel == "Website", od.total * 0.029 + 0.30, od.net_merch * 0.08).round(2)
    parts.append(gl_rows(od, "BB", "order_date", "5120", -fee, np.where(od.channel == "Website", "Shopify Payments", "TikTok Shop"), "order_id", **do))
    tpl = load("stg_bb_tpl_invoices", parse_dates=["service_month"])
    rate = tpl.set_index("service_month").postage_rate
    od["month"] = od.order_date.dt.to_period("M").dt.to_timestamp()
    ful = 3.10 + od.month.map(rate) + 0.45 * (od.units - 1).clip(lower=0)
    parts.append(gl_rows(od, "BB", "order_date", "5110", -ful, "3PL rate card", "order_id", **do))
    parts.append(gl_rows(tpl, "BB", "service_month", "5110", -tpl.storage_fee, "3PL storage", "tpl_invoice_no"))
    rfd = load("stg_bb_refunds", parse_dates=["refund_date"]).merge(od[["order_id", "attributed_creator_id"]], on="order_id")
    parts.append(gl_rows(rfd, "BB", "refund_date", "4195", -(rfd.refund_amount / 1.071), "Refunds", "refund_id",
                         channel="channel", product_sku="sku", creator_id="attributed_creator_id"))
    # creator cost accrual: contract fee on publication, commission on attributed orders, reversed on refunds
    cr = load("dim_creator").set_index("creator_id")
    ct = load("stg_bb_content_log", parse_dates=["published_date"])
    pub = ct[ct.status == "Published"].copy()
    pub["fee"] = pub.creator_id.map(cr.fee_per_video)
    parts.append(gl_rows(pub, "BB", "published_date", "6060", -pub.fee, "Creator contract", "video_id", creator_id="creator_id", product_sku="product_sku"))
    att = od[od.attributed_creator_id != ""].copy()
    att["comm"] = att.net_merch * att.attributed_creator_id.map(cr.commission_pct)
    parts.append(gl_rows(att, "BB", "order_date", "6060", -att.comm, "Creator commission", "order_id", creator_id="attributed_creator_id", channel="channel"))
    rfa = rfd[rfd.attributed_creator_id != ""].copy()
    rfa["comm"] = rfa.refund_amount / 1.071 * rfa.attributed_creator_id.map(cr.commission_pct)
    parts.append(gl_rows(rfa, "BB", "refund_date", "6060", rfa.comm, "Creator commission reversal", "refund_id", creator_id="attributed_creator_id"))
    sc = load("stg_bb_subscription_charges", parse_dates=["charge_date"])
    sc["sid"] = sc.subscription_id + " " + sc.charge_date.dt.strftime("%Y-%m-%d")
    parts.append(gl_rows(sc, "BB", "charge_date", "6040", -sc.amount, "Subscriptions", "sid"))

    ex = load("stg_expenses", parse_dates=["txn_date"])
    ex = ex[ex.treatment == "pnl"]
    for ent in ("AR", "BB"):
        e = ex[ex.entity_id == ent]
        parts.append(gl_rows(e, ent, "txn_date", e.account_code.astype(str).values, e.amount, "Bank/card feed", "expense_id"))

    gl = pd.concat(parts, ignore_index=True)
    for c in ["location_id", "tech_id", "channel", "product_sku", "creator_id"]:
        gl[c] = gl[c].fillna("") if c in gl else ""
    gl["account_code"] = gl.account_code.astype(str)
    gl = gl[gl.posting_date <= AS_OF].sort_values(["entity_id", "posting_date", "account_code"]).reset_index(drop=True)
    gl.insert(0, "gl_id", [f"GL{i + 1:07d}" for i in range(len(gl))])
    gl["posting_date"] = gl.posting_date.dt.date
    save(gl, "fact_gl")
    return gl


# ============================================================================ cash
def build_cash():
    rows = []
    pay = load("recon_ar_payment_matches", parse_dates=["txn_date", "deposit_date"])
    pay = pay[pay.match_status != "Duplicate export row - excluded"]
    for p in pay.itertuples():
        if p.txn_type == "Refund":
            rows.append(("AR", p.txn_date, "Customer refunds", p.gross_amount, p.source))
            continue
        if p.source == "Cash":
            rows.append(("AR", p.deposit_date, "Customer receipts", p.amount_deposited, p.source))
        else:
            rows.append(("AR", p.txn_date, "Customer receipts", p.gross_amount, p.source))
        if p.fee:
            rows.append(("AR", p.txn_date, "Processing fees", -p.fee, p.source))
    for p in load("stg_ar_supplier_payments", parse_dates=["payment_date"]).itertuples():
        rows.append(("AR", p.payment_date, "Parts suppliers", -p.amount, "AP"))
    for p in load("stg_ar_technician_payouts", parse_dates=["pay_date"]).itertuples():
        if p.status == "Paid":
            rows.append(("AR", p.pay_date, "Technician payouts", -p.amount_paid, "Payroll"))
    for p in load("stg_bb_shopify_payouts", parse_dates=["payout_date"]).itertuples():
        rows += [("BB", p.payout_date, "Customer receipts", p.charges, "Shopify"), ("BB", p.payout_date, "Processing fees", -p.fees, "Shopify"),
                 ("BB", p.payout_date, "Customer refunds", -p.refunds, "Shopify")]
    for p in load("stg_bb_tiktok_shop_settlements", parse_dates=["settlement_date"]).itertuples():
        if p.status == "Settled":
            rows += [("BB", p.settlement_date, "Customer receipts", p.gross_sales, "TikTok Shop"),
                     ("BB", p.settlement_date, "Processing fees", -p.platform_fees, "TikTok Shop"),
                     ("BB", p.settlement_date, "Customer refunds", -p.refunds, "TikTok Shop")]
    for p in load("stg_bb_inventory_purchase_orders", parse_dates=["deposit_date", "balance_date"]).itertuples():
        rows.append(("BB", p.deposit_date, "Inventory purchases", -p.deposit_paid, "PO"))
        if p.balance_paid:
            rows.append(("BB", p.balance_date, "Inventory purchases", -p.balance_paid, "PO"))
    for p in load("stg_bb_tpl_invoices", parse_dates=["paid_date"]).itertuples():
        if p.paid_amount:
            rows.append(("BB", p.paid_date, "Fulfillment (3PL)", -p.paid_amount, "3PL"))
    for p in load("stg_bb_creator_payments", parse_dates=["payment_date"]).itertuples():
        rows.append(("BB", p.payment_date, "Creator payouts", -p.amount, p.method))
    for p in load("stg_bb_subscription_charges", parse_dates=["charge_date"]).itertuples():
        rows.append(("BB", p.charge_date, "Software subscriptions", -p.amount, "Card"))
    ex = load("stg_expenses", parse_dates=["txn_date"])
    for p in ex[ex.is_cash].itertuples():
        cat = {"pnl": "Operating expenses", "balance_sheet": "Owner distributions & contributions" if p.account_code == "EQUITY" else "Sales tax remitted"}[p.treatment]
        rows.append((p.entity_id, p.txn_date, cat, p.amount, p.funding_account))
    cash = pd.DataFrame(rows, columns=["entity_id", "cash_date", "cash_category", "amount", "channel"])
    cash["amount"] = cash.amount.round(2)
    cash = cash[(cash.cash_date <= AS_OF) & (cash.amount != 0)].sort_values(["entity_id", "cash_date"]).reset_index(drop=True)
    cash["cash_date"] = cash.cash_date.dt.date
    save(cash, "fact_cash")
    return cash


# ============================================================================ balances & proof
def build_balances(gl, cash):
    ob = pd.read_csv(RAW / "shared" / "opening_balances.csv").set_index("entity_id")
    gl = gl.assign(posting_date=pd.to_datetime(gl.posting_date))
    cash = cash.assign(cash_date=pd.to_datetime(cash.cash_date))
    inv = load("recon_ar_invoice_status", parse_dates=["invoice_date", "write_off_date"])
    inv = inv[inv.invoice_status == "Issued"]
    pay = load("recon_ar_payment_matches", parse_dates=["txn_date", "deposit_date"])
    pay = pay[pay.match_status != "Duplicate export row - excluded"]
    tech = load("dim_technician")
    pct = dict(zip(tech.tech_id, tech.commission_pct))
    out = []
    for me in MONTHS + pd.offsets.MonthEnd(0):
        r = {"month": me.to_period("M").to_timestamp().date(), "month_end": me.date()}
        for ent in ("AR", "BB"):
            g = gl[(gl.entity_id == ent) & (gl.posting_date <= me)]
            c = cash[(cash.entity_id == ent) & (cash.cash_date <= me)]
            row = dict(r, entity_id=ent)
            row["cash"] = round(ob.loc[ent, "opening_cash"] + c.amount.sum(), 2)
            row["cum_net_income"] = round(g.amount.sum(), 2)
            eq_flows = c[c.cash_category == "Owner distributions & contributions"].amount.sum()
            row["cum_owner_flows"] = round(eq_flows, 2)
            if ent == "AR":
                i = inv[inv.invoice_date <= me]
                p = pay[(pay.txn_date <= me) & pay.match_status.str.startswith("Matched")]
                wo = inv[(inv.write_off_date <= me)].write_off_amount.sum()
                row["accounts_receivable"] = round(i.invoice_total.sum() - p.applied_amount.sum() - wo, 2)
                row["inventory"] = 0.0
                sp = globals().get("_sp")
                if sp is None:
                    sp = load("stg_ar_supplier_payments", parse_dates=["payment_date"]); globals()["_sp"] = sp
                # supplier AP = parts + freight accrued - supplier payments (disputed over-billing is not a liability)
                # technician payable = commission accrued - payouts paid
                row["payables"] = round(-g[g.account_code == "5000"].amount.sum() - sp[sp.payment_date <= me].amount.sum()
                                        - g[g.account_code == "5010"].amount.sum() + c[c.cash_category == "Technician payouts"].amount.sum(), 2)
                cashp = pay[pay.source == "Cash"]
                collected = cashp[cashp.txn_date <= me].gross_amount.sum()
                dep = cashp[cashp.deposit_date <= me]
                row["undeposited_funds"] = round(collected - dep.amount_deposited.sum() - (dep.gross_amount - dep.amount_deposited).sum(), 2)
                unapplied = p.unapplied_amount.sum() + pay[(pay.txn_date <= me) & (pay.match_status == "Unmatched")].gross_amount.sum()
                row["customer_credits_unapplied"] = round(unapplied, 2)
                tax = i.sales_tax.sum()
                row["sales_tax_payable"] = round(tax + c[c.cash_category == "Sales tax remitted"].amount.sum(), 2)
                row["platform_receivable"] = 0.0
            else:
                od = globals().get("_od")
                if od is None:
                    od = load("stg_bb_orders", parse_dates=["order_date"]); globals()["_od"] = od
                    globals()["_rf"] = load("stg_bb_refunds", parse_dates=["refund_date"])
                    globals()["_po"] = load("stg_bb_inventory_purchase_orders", parse_dates=["received_date"])
                    globals()["_ex"] = load("stg_expenses", parse_dates=["txn_date"])
                rf, po, ex = globals()["_rf"], globals()["_po"], globals()["_ex"]
                o = od[od.order_date <= me]
                f = rf[rf.refund_date <= me]
                fees = -g[g.account_code == "5120"].amount.sum()
                received = c[c.cash_category.isin(["Customer receipts", "Processing fees", "Customer refunds"])].amount.sum()
                row["platform_receivable"] = round(o.total.sum() - fees - f.refund_amount.sum() - received, 2)
                row["accounts_receivable"] = 0.0
                non_cash_inv = -ex[(ex.entity_id == "BB") & (~ex.is_cash) & (ex.txn_date <= me)].amount.sum()
                cogs = -g[g.account_code == "5100"].amount.sum()
                rec = po[po.received_date <= me].po_amount.sum()
                row["inventory"] = round(ob.loc[ent, "opening_inventory"] + rec - cogs - non_cash_inv, 2)
                inv_paid = -c[c.cash_category == "Inventory purchases"].amount.sum()
                ful_acc = -g[g.account_code == "5110"].amount.sum()
                ful_paid = -c[c.cash_category == "Fulfillment (3PL)"].amount.sum()
                cr_acc = -g[g.account_code == "6060"].amount.sum() - (-g[(g.account_code == "6060") & (g.source == "Bank/card feed")].amount.sum())
                cr_paid = -c[c.cash_category == "Creator payouts"].amount.sum()
                row["payables"] = round((rec - inv_paid) + (ful_acc - ful_paid) + (cr_acc - cr_paid), 2)
                row["customer_credits_unapplied"] = 0.0
                row["undeposited_funds"] = 0.0
                tax = o.tax.sum() - (f.refund_amount * (0.071 / 1.071)).sum()
                row["sales_tax_payable"] = round(tax + c[c.cash_category == "Sales tax remitted"].amount.sum(), 2)
            assets = row["cash"] + row["accounts_receivable"] + row["platform_receivable"] + row["inventory"] + row["undeposited_funds"]
            liab = row["payables"] + row["customer_credits_unapplied"] + row["sales_tax_payable"]
            row["equity_from_balances"] = round(assets - liab, 2)
            row["equity_from_pnl"] = round(ob.loc[ent, "opening_cash"] + ob.loc[ent, "opening_inventory"] + row["cum_net_income"] + row["cum_owner_flows"], 2)
            row["balance_check_difference"] = round(row["equity_from_balances"] - row["equity_from_pnl"], 2)
            out.append(row)
    bal = pd.DataFrame(out)
    save(bal, "balances_monthly")
    return bal


# ============================================================================ budget
def build_budget(pnl_m):
    acc = load("dim_account").astype({"account_code": str})
    sec = dict(zip(acc.account_code, acc.pnl_section))
    ga = pd.read_csv(REF / "budget_assumptions.csv")
    planned = pd.read_csv(REF / "budget_planned_items.csv", dtype={"account_code": str}, parse_dates=["month"])
    rows = []
    for g in ga.itertuples():
        py = pnl_m[(pnl_m.entity_id == g.entity_id) & (pd.to_datetime(pnl_m.month).dt.year == g.fiscal_year - 1)]
        for r in py.itertuples():
            if sec[r.account_code] != g.scope or r.account_code in ("6090", "6095"):
                continue
            m = pd.Timestamp(r.month) + pd.DateOffset(years=1)
            rows.append((g.entity_id, m.date(), r.account_code, round(r.amount * (1 + g.growth_vs_prior_year), 2)))
    b = pd.DataFrame(rows, columns=["entity_id", "month", "account_code", "budget_amount"])
    # bad debt budgeted at 0.8% of revenue
    rev = b[b.account_code.map(sec) == "Revenue"].groupby(["entity_id", "month"]).budget_amount.sum().reset_index()
    bd = rev[rev.entity_id == "AR"].assign(account_code="6095", budget_amount=lambda x: (-x.budget_amount * 0.008).round(2))
    pl = planned.assign(month=planned.month.dt.date).rename(columns={"amount": "budget_amount"})[["entity_id", "month", "account_code", "budget_amount"]]
    b = pd.concat([b, bd[["entity_id", "month", "account_code", "budget_amount"]], pl]).groupby(["entity_id", "month", "account_code"], as_index=False).budget_amount.sum()
    b = b[pd.to_datetime(b.month) <= AS_OF]
    save(b, "fact_budget")
    return b


# ============================================================================ aggregates
def aggregates(gl, cash, bal):
    acc = load("dim_account").astype({"account_code": str})
    gl = gl.assign(posting_date=pd.to_datetime(gl.posting_date))
    gl["month"] = gl.posting_date.dt.to_period("M").dt.to_timestamp()
    pnl_m = gl.groupby(["entity_id", "month", "account_code"], as_index=False).amount.sum().round(2)
    pnl_m["month"] = pnl_m.month.dt.date
    save(pnl_m, "pnl_monthly")

    # weekly with day pro-ration for fixed monthly costs
    pror = set(acc.loc[acc.prorate_weekly == 1, "account_code"])
    fixed = gl[gl.account_code.isin(pror)].groupby(["entity_id", "month", "account_code"], as_index=False).amount.sum()
    days = []
    for r in fixed.itertuples():
        dr = pd.date_range(r.month, r.month + pd.offsets.MonthEnd(0))
        days.append(pd.DataFrame({"entity_id": r.entity_id, "date": dr, "account_code": r.account_code, "amount": r.amount / len(dr)}))
    var = gl[~gl.account_code.isin(pror)][["entity_id", "posting_date", "account_code", "amount"]].rename(columns={"posting_date": "date"})
    w = pd.concat(days + [var])
    w["week_start"] = (w.date - pd.to_timedelta(w.date.dt.weekday, unit="D")).dt.date
    pnl_w = w.groupby(["entity_id", "week_start", "account_code"], as_index=False).amount.sum().round(2)
    save(pnl_w, "pnl_weekly")

    budget = build_budget(pnl_m)

    # KPIs per entity-month
    sec = dict(zip(acc.account_code, acc.pnl_section))
    pnl_m["section"] = pnl_m.account_code.map(sec)
    k = pnl_m.pivot_table(index=["entity_id", "month"], columns="section", values="amount", aggfunc="sum", fill_value=0).reset_index()
    k.columns.name = None
    k = k.rename(columns={"Revenue": "revenue", "Direct Costs": "direct_costs", "Operating Expenses": "operating_expenses"})
    k["direct_costs"], k["operating_expenses"] = -k.direct_costs, -k.operating_expenses
    k["gross_profit"] = k.revenue - k.direct_costs
    k["operating_profit"] = k.gross_profit - k.operating_expenses
    k["gross_margin_pct"] = np.where(k.revenue != 0, k.gross_profit / k.revenue, 0)
    k["operating_margin_pct"] = np.where(k.revenue != 0, k.operating_profit / k.revenue, 0)
    budget["section"] = budget.account_code.map(sec)
    bk = budget.pivot_table(index=["entity_id", "month"], columns="section", values="budget_amount", aggfunc="sum", fill_value=0).reset_index()
    bk["budget_revenue"] = bk["Revenue"]
    bk["budget_operating_profit"] = bk["Revenue"] + bk["Direct Costs"] + bk["Operating Expenses"]
    k = k.merge(bk[["entity_id", "month", "budget_revenue", "budget_operating_profit"]], on=["entity_id", "month"], how="left")
    b2 = bal[["entity_id", "month", "cash", "accounts_receivable", "platform_receivable", "inventory"]].copy()
    k = k.merge(b2, on=["entity_id", "month"], how="left")
    cash = cash.assign(month=pd.to_datetime(cash.cash_date).dt.to_period("M").dt.to_timestamp().dt.date)
    cf = cash.groupby(["entity_id", "month"]).amount.sum().rename("net_cash_flow").reset_index()
    k = k.merge(cf, on=["entity_id", "month"], how="left")
    # volumes
    inv = load("recon_ar_invoice_status", parse_dates=["invoice_date"])
    live = inv[inv.invoice_status == "Issued"].assign(month=lambda x: x.invoice_date.dt.to_period("M").dt.to_timestamp().dt.date)
    jv = live.groupby("month").agg(jobs=("job_id", "count"), paid_jobs=("revenue_ex_tax", lambda s: (s > 0).sum())).reset_index().assign(entity_id="AR")
    od = load("stg_bb_orders", parse_dates=["order_date"]).assign(month=lambda x: x.order_date.dt.to_period("M").dt.to_timestamp().dt.date)
    od["attributed_creator_id"] = od.attributed_creator_id.fillna("")
    ov = od.groupby("month").agg(orders=("order_id", "count")).reset_index().assign(entity_id="BB")
    k = k.merge(pd.concat([jv, ov]), on=["entity_id", "month"], how="left")
    k["volume"] = k.jobs.fillna(k.orders)
    k["revenue_per_unit"] = np.where(k.volume > 0, k.revenue / k.volume, 0)   # avg ticket (AR) / AOV (BB)
    k = k.round(4)
    save(k, "kpi_monthly")

    # ---- job profitability & technicians
    tech = load("dim_technician")
    pct = dict(zip(tech.tech_id, tech.commission_pct))
    live = live.copy()
    live["commission"] = np.where(live.job_type == "Warranty Callback", 0.0, (live.service_fee + live.labor_amount - live.discount_amount) * live.tech_id.map(pct)).round(2)
    live["revenue"] = (live.labor_amount + live.service_fee + live.parts_amount - live.discount_amount).round(2)
    live["gross_profit"] = (live.revenue - live.parts_cost - live.commission).round(2)
    live["gross_margin_pct"] = np.where(live.revenue > 0, live.gross_profit / live.revenue, np.nan)
    live["profitability_flag"] = np.select([live.job_type == "Warranty Callback", live.gross_profit < 0, live.gross_margin_pct < 0.30],
                                           ["Callback (cost only)", "Loss-making", "Low margin (<30%)"], "Profitable")
    jp = live[["job_id", "invoice_number", "invoice_date", "month", "location_id", "tech_id", "customer_type", "appliance", "job_type",
               "revenue", "parts_cost", "commission", "gross_profit", "gross_margin_pct", "profitability_flag", "payment_status"]]
    save(jp, "job_profitability")
    t = jp.groupby(["tech_id", "location_id", "month"]).agg(
        jobs=("job_id", "count"), callbacks=("job_type", lambda s: (s == "Warranty Callback").sum()),
        revenue=("revenue", "sum"), parts_cost=("parts_cost", "sum"), commission=("commission", "sum"),
        gross_profit=("gross_profit", "sum"), loss_jobs=("profitability_flag", lambda s: s.isin(["Loss-making", "Callback (cost only)"]).sum())).reset_index()
    rf = gl[(gl.entity_id == "AR") & (gl.account_code == "4095")].groupby(["tech_id", "month"]).amount.sum()
    t["refunds"] = [rf.get((a, pd.Timestamp(b)), 0.0) for a, b in zip(t.tech_id, t.month)]
    t["net_revenue"] = t.revenue + t.refunds
    t["gross_profit"] = t.gross_profit + t.refunds
    t["avg_ticket"] = t.revenue / (t.jobs - t.callbacks).clip(lower=1)
    t["gross_profit_per_job"] = t.gross_profit / t.jobs
    t["gross_margin_pct"] = np.where(t.net_revenue > 0, t.gross_profit / t.net_revenue, 0)
    t["callback_rate"] = t.callbacks / t.jobs
    save(t.round(4), "technician_monthly")

    # ---- locations: direct GP + rent (direct) + vehicles (by tech) + other opex allocated by revenue share
    l = t.groupby(["location_id", "month"]).agg(jobs=("jobs", "sum"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum"),
                                                 techs=("tech_id", "nunique")).reset_index()
    l["month"] = pd.to_datetime(l.month)
    ex = load("stg_expenses", parse_dates=["txn_date"])
    rent = ex[(ex.entity_id == "AR") & (ex.account_code == "6000")].copy()
    rent["location_id"] = rent.description.map(lambda s: "L01" if "NORTH DALLAS" in s else ("L02" if "FORT WORTH" in s else "L03"))
    rent["month"] = rent.txn_date.dt.to_period("M").dt.to_timestamp()
    rentm = rent.groupby(["location_id", "month"]).amount.sum()
    arm = gl[(gl.entity_id == "AR")]
    veh = arm[arm.account_code == "6020"].groupby("month").amount.sum()
    other = arm[(arm.account_code.str.startswith("6")) & (~arm.account_code.isin(["6000", "6020"])) & (arm.location_id == "")].groupby("month").amount.sum()
    other_loc = arm[(arm.account_code.str.startswith("6")) & (arm.location_id != "")].groupby(["location_id", "month"]).amount.sum()
    l["rent"] = [rentm.get((a, b), 0.0) for a, b in zip(l.location_id, l.month)]
    tot = l.groupby("month").agg(T=("techs", "sum"), R=("net_revenue", "sum"))
    l["vehicles_allocated"] = [veh.get(m, 0) * tc / tot.loc[m, "T"] for m, tc in zip(l.month, l.techs)]
    l["overhead_allocated"] = [other.get(m, 0) * rv / tot.loc[m, "R"] + other_loc.get((a, m), 0) for a, m, rv in zip(l.location_id, l.month, l.net_revenue)]
    l["location_operating_profit"] = l.gross_profit + l.rent + l.vehicles_allocated + l.overhead_allocated
    l["operating_margin_pct"] = np.where(l.net_revenue > 0, l.location_operating_profit / l.net_revenue, 0)
    l["month"] = l.month.dt.date
    save(l.round(2), "location_monthly")

    # ---- products (beauty brand)
    bb = gl[gl.entity_id == "BB"]
    pm = bb[bb.product_sku != ""].pivot_table(index=["product_sku", "month"], columns="account_code", values="amount", aggfunc="sum", fill_value=0).reset_index()
    for c in ["4100", "4190", "4195", "5100", "6060"]:
        if c not in pm:
            pm[c] = 0.0
    ln = load("stg_bb_order_lines").merge(od[["order_id", "month", "units", "total", "net_merch", "channel"]], on="order_id")
    ln["month"] = pd.to_datetime(ln.month)
    units = ln.groupby(["sku", "month"]).quantity.sum()
    # allocate order-level costs (fulfillment, fees, shipping income) to lines by share of order net merch
    ln["share"] = np.where(ln.net_merch > 0, ln.line_net / ln.net_merch, 1 / ln.groupby("order_id").sku.transform("count"))
    ordc = bb[bb.product_sku == ""].groupby(["source_id", "account_code"]).amount.sum().unstack(fill_value=0)
    for c in ["4110", "5110", "5120", "6060"]:
        if c not in ordc:
            ordc[c] = 0.0
    ln = ln.join(ordc[["4110", "5110", "5120", "6060"]].rename(columns=lambda c: "o" + c), on="order_id")
    for c in ["o4110", "o5110", "o5120", "o6060"]:
        ln[c] = ln[c].fillna(0) * ln.share
    alloc = ln.groupby(["sku", "month"])[["o4110", "o5110", "o5120", "o6060"]].sum()
    pm["units"] = [units.get((s, m), 0) for s, m in zip(pm.product_sku, pm.month)]
    for c in ["o4110", "o5110", "o5120", "o6060"]:
        pm[c] = [alloc[c].get((s, m), 0.0) for s, m in zip(pm.product_sku, pm.month)]
    p = pd.DataFrame({"product_sku": pm.product_sku, "month": pm.month.dt.date, "units": pm.units,
                      "gross_sales": pm["4100"], "discounts": pm["4190"], "refunds": pm["4195"], "shipping_income": pm.o4110})
    p["net_revenue"] = p.gross_sales + p.discounts + p.refunds + p.shipping_income
    p["cogs"] = -pm["5100"]
    p["fulfillment"] = -pm.o5110
    p["payment_fees"] = -pm.o5120
    p["gross_profit"] = p.net_revenue - p.cogs - p.fulfillment - p.payment_fees
    p["creator_cost"] = -(pm["6060"] + pm.o6060)
    p["contribution_profit"] = p.gross_profit - p.creator_cost
    p["contribution_margin_pct"] = np.where(p.net_revenue > 0, p.contribution_profit / p.net_revenue, 0)
    p["refund_rate_pct"] = np.where(p.gross_sales > 0, -p.refunds / (p.gross_sales + p.discounts), 0)
    save(p.round(4), "product_monthly")

    # ---- creators
    ct = load("stg_bb_content_log", parse_dates=["produced_date", "published_date"])
    ct["month_p"] = ct.produced_date.dt.to_period("M").dt.to_timestamp()
    ct["month_pub"] = ct.published_date.dt.to_period("M").dt.to_timestamp()
    prod = ct.groupby(["creator_id", "month_p"]).video_id.count()
    pubc = ct[ct.status == "Published"].groupby(["creator_id", "month_pub"]).agg(videos_published=("video_id", "count"), views=("views", "sum"),
                                                                                  engagements=("likes", "sum"), comments=("comments", "sum"), shares=("shares", "sum"), saves=("saves", "sum"))
    pubc["engagements"] = pubc.engagements + pubc.comments + pubc.shares + pubc.saves
    cost = bb[(bb.creator_id != "") & (bb.account_code == "6060")].groupby(["creator_id", "month"]).amount.sum()
    attr = bb[(bb.creator_id != "")].copy()
    rev_codes = ["4100", "4110", "4190", "4195"]
    cogs_codes = ["5100", "5110", "5120"]
    ar_ = attr[attr.account_code.isin(rev_codes)].groupby(["creator_id", "month"]).amount.sum()
    ac_ = attr[attr.account_code.isin(cogs_codes)].groupby(["creator_id", "month"]).amount.sum()
    ao_ = od[od.attributed_creator_id != ""].assign(month=lambda x: pd.to_datetime(x.month)).groupby(["attributed_creator_id", "month"]).order_id.count()
    keys = sorted(set(prod.index) | set(pubc.index) | set(cost.index) | set(ar_.index))
    crows = []
    for cid, m in keys:
        crows.append(dict(creator_id=cid, month=pd.Timestamp(m).date(), videos_produced=int(prod.get((cid, m), 0)),
                          videos_published=int(pubc.videos_published.get((cid, m), 0)), views=int(pubc.views.get((cid, m), 0)),
                          engagements=int(pubc.engagements.get((cid, m), 0)), creator_cost=-cost.get((cid, m), 0.0),
                          attributed_orders=int(ao_.get((cid, m), 0)), attributed_net_revenue=ar_.get((cid, m), 0.0),
                          attributed_gross_profit=ar_.get((cid, m), 0.0) + ac_.get((cid, m), 0.0)))
    cm = pd.DataFrame(crows)
    cr = load("dim_creator")[["creator_id", "handle", "platform", "tier"]]
    gifted = load("dim_creator").set_index("creator_id")
    cm = cm.merge(cr, on="creator_id")
    cm["engagement_rate"] = np.where(cm.views > 0, cm.engagements / cm.views, 0)
    cm["cost_per_published_video"] = np.where(cm.videos_published > 0, cm.creator_cost / cm.videos_published, 0)
    cm["net_profit_after_creator_cost"] = cm.attributed_gross_profit - cm.creator_cost
    cm["roas"] = np.where(cm.creator_cost > 0, cm.attributed_net_revenue / cm.creator_cost, np.nan)
    cm["creator_roi"] = np.where(cm.creator_cost > 0, cm.net_profit_after_creator_cost / cm.creator_cost, np.nan)
    save(cm.round(4), "creator_monthly")
    return pnl_m


def main():
    print("Building financial model")
    gl = build_gl()
    cash = build_cash()
    bal = build_balances(gl, cash)
    aggregates(gl, cash, bal)
    b = bal[bal.month_end == bal.month_end.max()]
    print(b[["entity_id", "cash", "accounts_receivable", "platform_receivable", "inventory", "payables", "balance_check_difference"]].to_string())
    print("max |balance check difference|:", bal.balance_check_difference.abs().max())


if __name__ == "__main__":
    main()
