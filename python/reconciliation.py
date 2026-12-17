"""
Step 2 of the pipeline: reconciliation and audit.

Appliance repair (entity AR)
  1. Match customer payments (Square, Zelle, Venmo, cash, check) to Housecall Pro invoices
     - exact invoice reference -> customer name + amount -> customer name partial ->
       surname + amount -> unmatched. Payments that quote a voided invoice are redirected
       to its replacement invoice.
  2. Invoice status, open balance, aging and 120-day write-off rule
  3. Duplicate export rows, duplicate customer payments (overpayments), refunds,
     cash deposit shortages, unidentified receipts
  4. Supplier invoices vs parts used on jobs; supplier payments vs invoices
  5. Technician payouts vs commission recalculated from jobs

Beauty brand (entity BB)
  6. Creator invoices vs contract and content log (videos, rate, commission, duplicates)
  7. Creator code activity with no recent content (leaked codes)
  8. 3PL invoices vs orders shipped
  9. Shopify payouts and TikTok Shop settlements vs order-level expectation
 10. Subscription charges: after cancellation, duplicates, unused seats, renewals

Both
 11. Expense exceptions: uncategorized, unusually large, duplicate vendor charges

Every finding is written to data/processed/exception_log.csv.

Run:  python python/reconciliation.py
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
AS_OF = pd.Timestamp("2026-11-30")
WRITE_OFF_DAYS = 120
TOL = 0.01

EXC: list[dict] = []


def exc(entity, area, etype, severity, record_id, date, amount, detail, action):
    EXC.append(dict(entity_id=entity, area=area, exception_type=etype, severity=severity, record_id=record_id,
                    txn_date=pd.Timestamp(date).date() if pd.notna(date) else None, amount=round(float(amount), 2),
                    detail=detail, suggested_action=action, status="Open"))


def load(name, **kw):
    return pd.read_csv(PROC / f"{name}.csv", keep_default_na=False, na_values=[""], **kw)


def save(df, name):
    df.to_csv(PROC / f"{name}.csv", index=False)
    print(f"  {name:38s} {len(df):>8,} rows")


def aging_bucket(days):
    if days <= 30:
        return "0-30"
    if days <= 60:
        return "31-60"
    if days <= 90:
        return "61-90"
    return "90+"


# ============================================================================ AR: payments
def match_customer_payments():
    inv = load("stg_ar_invoices", parse_dates=["invoice_date", "job_date"])
    pay = load("stg_ar_payments", parse_dates=["txn_date", "deposit_date"])
    inv["customer_norm"] = inv.customer_name.str.upper().str.replace(r"[^A-Z ]", "", regex=True).str.strip()
    void_map = {n: n + "-R" for n in inv.loc[inv.invoice_status == "Void", "invoice_number"]}
    live = inv[(inv.invoice_status == "Issued")].set_index("invoice_number")
    open_bal = live.invoice_total.to_dict()
    total = live.invoice_total.to_dict()
    inv_date = live.invoice_date.to_dict()
    by_name, by_surname = defaultdict(list), defaultdict(list)
    for n, nm, ty in zip(live.index, live.customer_norm, live.customer_type):
        by_name[nm].append(n)
        if ty == "Residential":
            by_surname[nm.split()[-1]].append(n)

    pay["match_status"], pay["match_rule"], pay["matched_invoice"] = "", "", ""
    pay["applied_amount"], pay["unapplied_amount"] = 0.0, 0.0
    pay = pay.sort_values(["txn_date", "payment_id"]).reset_index(drop=True)
    paid_history = defaultdict(list)          # invoice -> [(date, amount)]

    def apply(i, n, rule):
        amt = pay.at[i, "gross_amount"]
        applied = min(amt, max(open_bal[n], 0.0))
        open_bal[n] = round(open_bal[n] - applied, 2)
        pay.at[i, "matched_invoice"] = n
        pay.at[i, "match_rule"] = rule
        pay.at[i, "applied_amount"] = round(applied, 2)
        pay.at[i, "unapplied_amount"] = round(amt - applied, 2)
        pay.at[i, "match_status"] = "Matched" if amt - applied <= TOL else "Matched - overpayment"
        paid_history[n].append((pay.at[i, "txn_date"], amt))

    for i, p in pay.iterrows():
        if p.is_export_duplicate:
            pay.at[i, "match_status"] = "Duplicate export row - excluded"
            continue
        if p.txn_type == "Refund":
            ref = void_map.get(p.invoice_ref, p.invoice_ref)
            pay.at[i, "match_status"], pay.at[i, "matched_invoice"], pay.at[i, "match_rule"] = "Refund", ref, "Refund reference"
            continue
        ref = p.invoice_ref
        rule_suffix = ""
        if ref in void_map:
            ref, rule_suffix = void_map[ref], " (void -> replacement)"
        if ref and ref in open_bal:
            apply(i, ref, "1 Exact invoice reference" + rule_suffix)
            continue
        amt, d = p.gross_amount, p.txn_date
        cands = [n for n in by_name.get(p.payer_name_norm, []) if inv_date[n] <= d and (d - inv_date[n]).days <= 150]
        exact = [n for n in cands if abs(open_bal[n] - amt) <= TOL and open_bal[n] > 0]
        if exact:
            apply(i, min(exact, key=lambda n: inv_date[n]), "2 Customer name + amount")
            continue
        partial = [n for n in cands if open_bal[n] > amt + TOL]
        if len(partial) == 1:
            apply(i, partial[0], "3 Customer name, partial amount")
            continue
        short = [n for n in cands if open_bal[n] > 0 and 0.85 <= amt / open_bal[n] < 1 - 1e-9]
        if short:
            apply(i, min(short, key=lambda n: inv_date[n]), "3 Customer name, short-paid (85-99%)")
            continue
        repeat = [n for n in cands if abs(total[n] - amt) <= TOL and open_bal[n] <= TOL and (d - inv_date[n]).days <= 10]
        if repeat:
            apply(i, repeat[0], "4 Customer name + amount, invoice already paid")
            continue
        surname = p.payer_name_norm.split()[-1] if p.payer_name_norm else ""
        sc = [n for n in by_surname.get(surname, []) if inv_date[n] <= d and (d - inv_date[n]).days <= 30
              and abs(open_bal[n] - amt) <= TOL and open_bal[n] > 0]
        if len(sc) == 1:
            apply(i, sc[0], "5 Surname + amount (different payer)")
            continue
        pay.at[i, "match_status"] = "Unmatched"
        pay.at[i, "unapplied_amount"] = amt

    # ---- invoice status --------------------------------------------------------------
    applied = pay[pay.match_status.str.startswith("Matched")].groupby("matched_invoice").agg(
        applied=("applied_amount", "sum"), overpaid=("unapplied_amount", "sum"), payments=("payment_id", "count"),
        last_payment=("txn_date", "max"))
    refunds = pay[pay.match_status == "Refund"].groupby("matched_invoice").agg(refunded=("gross_amount", lambda s: -s.sum()), refund_date=("txn_date", "max"))
    st = inv.set_index("invoice_number").join(applied).join(refunds)
    for c in ["applied", "overpaid", "payments", "refunded"]:
        st[c] = st[c].fillna(0.0)
    st.loc[st.invoice_status == "Void", ["applied", "overpaid"]] = 0.0
    st["open_balance"] = np.where(st.invoice_status == "Void", 0.0, (st.invoice_total - st.applied).round(2))
    st["days_outstanding"] = (AS_OF - st.invoice_date).dt.days
    # write-off rule: residential, still open WRITE_OFF_DAYS after invoice -> written off at that month end
    wo_due = st.invoice_date + pd.to_timedelta(WRITE_OFF_DAYS, unit="D")
    wo_date = wo_due + pd.offsets.MonthEnd(0)
    wo_mask = (st.customer_type == "Residential") & (st.open_balance > TOL) & (wo_date <= AS_OF) & (st.invoice_status == "Issued")
    st["write_off_date"] = pd.NaT
    st.loc[wo_mask, "write_off_date"] = wo_date[wo_mask]
    st["write_off_amount"] = np.where(wo_mask, st.open_balance, 0.0)
    st["ar_balance"] = (st.open_balance - st.write_off_amount).round(2)

    def status(r):
        if r.invoice_status == "Void":
            return "Void"
        if r.invoice_total == 0:
            return "No charge"
        if r.write_off_amount > 0:
            return "Written off"
        if r.overpaid > TOL:
            return "Overpaid"
        if r.open_balance <= TOL:
            return "Paid"
        if r.applied > 0:
            return "Partially paid"
        return "Unpaid"
    st["payment_status"] = st.apply(status, axis=1)
    st["aging_bucket"] = np.where(st.ar_balance > TOL, st.days_outstanding.apply(aging_bucket), "")
    st = st.reset_index()
    save(st.drop(columns=["customer_norm"]), "recon_ar_invoice_status")
    save(pay, "recon_ar_payment_matches")

    # ---- exceptions -------------------------------------------------------------------
    for p in pay[pay.match_status == "Duplicate export row - excluded"].itertuples():
        exc("AR", "Customer payments", "Duplicate export row", "Medium", p.source_txn_id, p.txn_date, p.gross_amount,
            f"Square transaction {p.source_txn_id} appears twice in the export; second copy excluded",
            "No action on cash; confirm export settings")
    for p in pay[pay.match_status == "Unmatched"].itertuples():
        exc("AR", "Customer payments", "Unmatched receipt", "High" if p.gross_amount >= 250 else "Medium", p.payment_id, p.txn_date,
            p.gross_amount, f"{p.source} receipt from '{p.payer_name}' memo '{p.memo}' has no matching invoice",
            "Identify payer; apply to invoice or reclassify")
    for p in pay[pay.match_status == "Matched - overpayment"].itertuples():
        exc("AR", "Customer payments", "Duplicate customer payment / overpayment", "High", p.payment_id, p.txn_date, p.unapplied_amount,
            f"{p.source} payment on {p.matched_invoice} exceeds open balance by ${p.unapplied_amount:,.2f}",
            "Refund customer or hold as credit")
    for p in pay[(pay.source.isin(["Cash"])) & (pay.amount_deposited < pay.gross_amount - TOL)].itertuples():
        exc("AR", "Cash handling", "Cash deposit shortage", "High", p.payment_id, p.deposit_date, p.gross_amount - p.amount_deposited,
            f"Tech {p.collected_by} logged ${p.gross_amount:,.2f} cash, bank deposit ${p.amount_deposited:,.2f}",
            "Review with technician; record cash short")
    for r in st[st.payment_status == "Partially paid"].itertuples():
        exc("AR", "Receivables", "Partial payment - balance open", "Medium" if r.open_balance < 500 else "High", r.invoice_number,
            r.invoice_date, r.open_balance, f"{r.customer_name}: paid ${r.applied:,.2f} of ${r.invoice_total:,.2f}",
            "Follow up for balance or approve adjustment")
    for r in st[(st.payment_status == "Unpaid") & (st.days_outstanding > 60)].itertuples():
        exc("AR", "Receivables", "Invoice overdue 60+ days", "High" if r.days_outstanding > 90 else "Medium", r.invoice_number,
            r.invoice_date, r.open_balance, f"{r.customer_name} ({r.customer_type}) {r.days_outstanding} days outstanding",
            "Escalate collection")
    for r in st[st.write_off_amount > 0].itertuples():
        exc("AR", "Receivables", "Written off (120-day rule)", "Low", r.invoice_number, r.write_off_date, r.write_off_amount,
            f"{r.customer_name} balance written off to bad debt", "Confirm write-off approval")
    for r in st[st.refunded > 0].itertuples():
        exc("AR", "Customer payments", "Refund issued", "Low", r.invoice_number, r.refund_date, r.refunded,
            f"Square refund on {r.invoice_number} ({r.customer_name})", "Confirm credit memo approval")
    return st, pay


# ============================================================================ AR: suppliers & payouts
def supplier_and_payouts(inv_status):
    jobs = load("stg_ar_invoices", parse_dates=["job_date"])
    live = jobs[(jobs.invoice_status == "Issued") & (jobs.parts_cost > 0)].copy()
    live["week_end"] = live.job_date + pd.to_timedelta((4 - live.job_date.dt.weekday) % 7, unit="D")
    used = live.groupby(["parts_supplier_id", "location_id", "week_end"]).agg(parts_used=("parts_cost", "sum"), jobs_with_parts=("job_id", "count")).reset_index()
    si = load("stg_ar_supplier_invoices", parse_dates=["invoice_date", "due_date"])
    m = si.merge(used, left_on=["supplier_id", "location_id", "invoice_date"], right_on=["parts_supplier_id", "location_id", "week_end"], how="left")
    m["parts_used"] = m.parts_used.fillna(0.0).round(2)
    m["expected_amount"] = (m.parts_used + m.freight).round(2)
    m["variance"] = (m.invoice_amount - m.expected_amount).round(2)
    sp = load("stg_ar_supplier_payments", parse_dates=["payment_date"])
    paid = sp.groupby("supplier_invoice_no").agg(amount_paid=("amount", "sum"), n_payments=("reference", "count"), last_paid=("payment_date", "max"))
    m = m.merge(paid, left_on="supplier_invoice_no", right_index=True, how="left")
    m["amount_paid"] = m.amount_paid.fillna(0.0).round(2)
    m["n_payments"] = m.n_payments.fillna(0).astype(int)
    m["balance_due"] = (m.invoice_amount - m.amount_paid).round(2)
    m["status"] = np.select([m.n_payments > 1, m.balance_due < -TOL, m.balance_due <= TOL, m.due_date < AS_OF],
                            ["Duplicate payment", "Overpaid", "Paid", "Past due"], "Open - not yet due")
    m.loc[(m.variance > TOL) & (m.balance_due > TOL) & (m.amount_paid > 0), "status"] = "Short-paid - disputed"
    save(m.drop(columns=["parts_supplier_id", "week_end"]), "recon_ar_supplier_invoices")
    for r in m[m.variance.abs() > 1].itertuples():
        exc("AR", "Suppliers", "Supplier invoice variance", "High", r.supplier_invoice_no, r.invoice_date, r.variance,
            f"Invoice ${r.invoice_amount:,.2f} vs parts used on jobs + freight ${r.expected_amount:,.2f}", "Request credit memo")
    for r in m[m.n_payments > 1].itertuples():
        exc("AR", "Suppliers", "Duplicate supplier payment", "High", r.supplier_invoice_no, r.last_paid, r.amount_paid - r.invoice_amount,
            f"Invoice paid {r.n_payments} times (${r.amount_paid:,.2f} vs ${r.invoice_amount:,.2f})", "Recover overpayment / apply as credit")

    po = load("stg_ar_technician_payouts", parse_dates=["period_start", "period_end", "pay_date"])
    tech = load("dim_technician")
    pct = dict(zip(tech.tech_id, tech.commission_pct))
    live_all = jobs[jobs.invoice_status == "Issued"].copy()
    live_all["commission_base"] = np.where(live_all.job_type == "Warranty Callback", 0.0,
                                           live_all.service_fee + live_all.labor_amount - live_all.discount_amount)
    rows = []
    for r in po.itertuples():
        g = live_all[(live_all.tech_id == r.tech_id) & (live_all.job_date >= r.period_start) & (live_all.job_date <= r.period_end)]
        exp = round(g.commission_base.sum() * pct[r.tech_id], 2)
        rows.append(dict(payout_id=r.payout_id, tech_id=r.tech_id, period_start=r.period_start.date(), period_end=r.period_end.date(),
                         pay_date=r.pay_date.date() if pd.notna(r.pay_date) else None, status=r.status, expected_commission=exp,
                         commission_due=r.commission_due, amount_paid=r.amount_paid,
                         variance=round(r.amount_paid - exp, 2) if r.status == "Paid" else 0.0,
                         outstanding=exp if r.status != "Paid" else 0.0))
    pr = pd.DataFrame(rows)
    save(pr, "recon_ar_technician_payouts")
    for r in pr[pr.variance.abs() > 1].itertuples():
        exc("AR", "Technician payouts", "Payout does not match commission", "High", r.payout_id, r.pay_date, r.variance,
            f"{r.tech_id} paid ${r.amount_paid:,.2f}, commission from jobs ${r.expected_commission:,.2f}", "Recover in next payroll")
    for r in pr[pr.outstanding > 0].itertuples():
        exc("AR", "Technician payouts", "Outstanding technician payout", "Low", r.payout_id, r.period_end, r.outstanding,
            f"{r.tech_id} commission for {r.period_start}..{r.period_end} scheduled {r.pay_date or 'next run'}", "Accrue at month end")

    # callback rate by technician by quarter
    jq = live_all.assign(q=live_all.job_date.dt.to_period("Q").astype(str))
    cb = jq.groupby(["tech_id", "q"]).agg(jobs=("job_id", "count"), callbacks=("job_type", lambda s: (s == "Warranty Callback").sum())).reset_index()
    cb["callback_rate"] = cb.callbacks / cb.jobs
    for r in cb[(cb.callback_rate > 0.05) & (cb.jobs >= 60)].itertuples():
        exc("AR", "Operations", "High callback rate", "Medium", f"{r.tech_id} {r.q}", pd.Period(r.q).end_time.normalize(), 0,
            f"{r.tech_id}: {r.callbacks} warranty callbacks on {r.jobs} jobs ({r.callback_rate:.1%}) in {r.q}", "Coaching / ride-along review")
    return m, pr


# ============================================================================ BB
def beauty_brand_audits():
    od = load("stg_bb_orders", parse_dates=["order_date"])
    od["attributed_creator_id"] = od.attributed_creator_id.fillna("")
    rf = load("stg_bb_refunds", parse_dates=["refund_date"])
    ct = load("stg_bb_content_log", parse_dates=["produced_date", "published_date"])
    cr = load("dim_creator")
    ci = load("stg_bb_creator_invoices", parse_dates=["service_month", "invoice_date"])
    cp = load("stg_bb_creator_payments", parse_dates=["payment_date"])

    od["month"] = od.order_date.dt.to_period("M").dt.to_timestamp()
    od["refunded"] = od.order_id.map(rf.groupby("order_id").refund_amount.sum()).fillna(0.0)
    pubs = ct[ct.status == "Published"].assign(month=lambda x: x.published_date.dt.to_period("M").dt.to_timestamp())
    vids = pubs.groupby(["creator_id", "month"]).video_id.count()
    att = od[od.attributed_creator_id != ""].groupby(["attributed_creator_id", "month"]).agg(
        gross=("net_merch", "sum"), refunded=("refunded", "sum")).reset_index()
    att["net_rev"] = att.gross - att.refunded / 1.071
    att = att.set_index(["attributed_creator_id", "month"])
    c = cr.set_index("creator_id")
    paid = cp.groupby("creator_invoice_no").agg(amount_paid=("amount", "sum"), paid_date=("payment_date", "max"))
    ci = ci.merge(paid, left_on="creator_invoice_no", right_index=True, how="left")
    ci["amount_paid"] = ci.amount_paid.fillna(0.0)
    rows = []
    seen = {}
    for r in ci.sort_values("invoice_date").itertuples():
        key = (r.creator_id, r.service_month)
        pub = int(vids.get(key, 0))
        rate = float(c.loc[r.creator_id, "fee_per_video"])
        comm = round(float(att.net_rev.get(key, 0.0)) * float(c.loc[r.creator_id, "commission_pct"]), 2)
        expected = round(pub * rate + comm, 2)
        issues = []
        if key in seen:
            issues.append("Duplicate invoice for service month")
        if r.videos_billed > pub:
            issues.append(f"Billed {r.videos_billed} videos, {pub} published")
        if abs(r.rate_per_video - rate) > TOL:
            issues.append(f"Rate ${r.rate_per_video:,.0f} vs contract ${rate:,.0f}")
        if abs(r.commission_billed - comm) > 1.0:
            issues.append(f"Commission ${r.commission_billed:,.2f} vs ${comm:,.2f} net of refunds")
        approved = 0.0 if key in seen else expected
        seen[key] = r.creator_invoice_no
        overdue = r.amount_paid == 0 and (AS_OF - r.invoice_date).days > 15      # creator terms: net 15
        rows.append(dict(creator_invoice_no=r.creator_invoice_no, creator_id=r.creator_id, handle=c.loc[r.creator_id, "handle"],
                         service_month=r.service_month.date(), invoice_date=r.invoice_date.date(), videos_billed=r.videos_billed,
                         videos_published=pub, rate_billed=r.rate_per_video, contract_rate=rate, commission_billed=r.commission_billed,
                         commission_expected=comm, invoice_amount=r.invoice_amount, approved_amount=approved,
                         variance=round(r.invoice_amount - approved, 2), amount_paid=round(r.amount_paid, 2),
                         paid_date=r.paid_date.date() if pd.notna(r.paid_date) else None,
                         audit_result="; ".join(issues) if issues else "OK", overdue=overdue))
    ca = pd.DataFrame(rows)
    save(ca, "recon_bb_creator_invoices")
    for r in ca[ca.audit_result != "OK"].itertuples():
        sev = "High"
        etype = "Duplicate creator invoice" if r.audit_result.startswith("Duplicate") else "Creator invoice audit failure"
        exc("BB", "Creator payouts", etype, sev, r.creator_invoice_no, r.invoice_date, r.variance,
            f"{r.handle}: {r.audit_result}", "Recover overpayment" if r.amount_paid > r.approved_amount + TOL else "Hold payment and request corrected invoice")
    for r in ca[ca.overdue].itertuples():
        exc("BB", "Creator payouts", "Creator invoice overdue", "Medium", r.creator_invoice_no, r.invoice_date, r.invoice_amount,
            f"{r.handle} invoice unpaid {(AS_OF.date() - r.invoice_date).days} days", "Approve and pay")

    # ---- leaked codes: code orders with no content published in the previous 14 days
    od_att = od[od.attributed_creator_id != ""].copy()
    pub_dates = pubs.groupby("creator_id").published_date.apply(lambda s: np.sort(s.values))
    def recent(cid, d):
        arr = pub_dates.get(cid)
        if arr is None:
            return False
        lo = np.datetime64(d - timedelta(days=14))
        k = np.searchsorted(arr, lo)
        return k < len(arr) and arr[k] <= np.datetime64(d)
    od_att["has_recent_content"] = [recent(cid, d) for cid, d in zip(od_att.attributed_creator_id, od_att.order_date)]
    orphan = od_att[~od_att.has_recent_content].groupby(["attributed_creator_id", "month"]).agg(orders=("order_id", "count"), discount=("discount", "sum")).reset_index()
    save(orphan, "recon_bb_code_without_content")
    for r in orphan[orphan.orders >= 60].itertuples():
        exc("BB", "Marketing attribution", "Creator code used with no recent content", "Medium", f"{r.attributed_creator_id} {r.month:%Y-%m}",
            r.month + pd.offsets.MonthEnd(0), r.discount, f"{r.orders} orders used {r.attributed_creator_id}'s code with no video in the prior 14 days (discount ${r.discount:,.0f})",
            "Check coupon sites; rotate code")

    # ---- 3PL
    tpl = load("stg_bb_tpl_invoices", parse_dates=["service_month", "invoice_date", "paid_date"])
    ships = od.groupby("month").agg(orders_shipped=("order_id", "count"), extra_units=("units", lambda s: int((s - 1).clip(lower=0).sum())))
    tpl = tpl.merge(ships, left_on="service_month", right_index=True, how="left", suffixes=("", "_actual"))
    tpl["expected_amount"] = (tpl.orders_shipped * (tpl.pick_pack_rate + tpl.postage_rate) + tpl.extra_units_actual * 0.45 + tpl.storage_fee).round(2)
    tpl["variance"] = (tpl.invoice_amount - tpl.expected_amount).round(2)
    save(tpl, "recon_bb_tpl_invoices")
    for r in tpl[tpl.variance.abs() > 1].itertuples():
        exc("BB", "Fulfillment", "3PL invoice variance", "High", r.tpl_invoice_no, r.invoice_date, r.variance,
            f"Billed {r.orders_billed:,} orders, Shopify/TikTok shipped {r.orders_shipped:,}", "Dispute; short-pay variance")

    # ---- Shopify payouts & TikTok settlements vs order-level expectation
    web = od[od.channel == "Website"].copy()
    web["fee"] = (web.total * 0.029 + 0.30).round(2)
    web["pdate"] = web.order_date + pd.to_timedelta(np.where(web.order_date.dt.weekday < 3, 2, 4), unit="D")
    rfw = rf[rf.channel == "Website"].copy()
    rfw["pdate"] = rfw.refund_date + pd.to_timedelta(np.where(rfw.refund_date.dt.weekday < 3, 2, 4), unit="D")
    expct = web.groupby("pdate").agg(exp_charges=("total", "sum"), exp_fees=("fee", "sum")).join(rfw.groupby("pdate").agg(exp_refunds=("refund_amount", "sum")), how="outer").fillna(0)
    expct["expected_net"] = (expct.exp_charges - expct.exp_fees - expct.exp_refunds).round(2)
    sp = load("stg_bb_shopify_payouts", parse_dates=["payout_date"]).set_index("payout_date")
    pr = expct.join(sp, how="outer")
    pr["variance"] = (pr.net_payout.fillna(0) - pr.expected_net.fillna(0)).round(2)
    pr["status"] = np.where(pr.net_payout.isna(), "In transit", np.where(pr.variance.abs() <= 0.05, "Reconciled", "Variance"))
    pr.index.name = "payout_date"
    save(pr.reset_index(), "recon_bb_shopify_payouts")
    for r in pr[pr.status == "Variance"].reset_index().itertuples():
        exc("BB", "Sales channels", "Shopify payout variance", "High", r.payout_id, r.payout_date, r.variance, "Payout differs from orders - fees - refunds", "Investigate")

    # ---- subscriptions
    subs = load("stg_bb_subscriptions", parse_dates=["start_date", "cancel_date", "next_renewal_date"])
    ch = load("stg_bb_subscription_charges", parse_dates=["charge_date"])
    ch = ch.merge(subs[["subscription_id", "cancel_date", "billing_cycle"]], on="subscription_id")
    ch["ym"] = ch.charge_date.dt.to_period("M")
    ch["after_cancel"] = ch.cancel_date.notna() & (ch.charge_date > ch.cancel_date)
    ch["duplicate"] = ch.duplicated(subset=["subscription_id", "ym"], keep="first")
    save(ch.drop(columns=["ym"]), "recon_bb_subscription_charges")
    for r in ch[ch.after_cancel].itertuples():
        exc("BB", "Subscriptions", "Charged after cancellation", "High", r.subscription_id, r.charge_date, r.amount,
            f"{r.vendor} charged after cancellation on {r.cancel_date:%Y-%m-%d}", "Request refund from vendor")
    for r in ch[ch.duplicate].itertuples():
        exc("BB", "Subscriptions", "Duplicate subscription charge", "High", r.subscription_id, r.charge_date, r.amount,
            f"{r.vendor} charged twice in {r.charge_date:%b %Y}", "Request refund from vendor")
    subs["unused_seats"] = subs.seats_purchased - subs.seats_active
    last_price = ch.sort_values("charge_date").groupby("subscription_id").amount.last()
    subs["current_price"] = subs.subscription_id.map(last_price)
    subs["annualized_cost"] = np.where(subs.billing_cycle == "Annual", subs.current_price, subs.current_price * 12)
    subs.loc[subs.cancel_date.notna(), "annualized_cost"] = 0.0
    subs["days_to_renewal"] = (subs.next_renewal_date - AS_OF).dt.days
    save(subs, "recon_bb_subscriptions")
    for r in subs[(subs.unused_seats > 0) & subs.cancel_date.isna()].itertuples():
        per_seat = r.current_price / r.seats_purchased
        exc("BB", "Subscriptions", "Unused seats", "Low", r.subscription_id, AS_OF, per_seat * r.unused_seats * (1 if r.billing_cycle == "Annual" else 12),
            f"{r.vendor}: {r.unused_seats} of {r.seats_purchased} seats unused", "Remove seats before renewal")
    for r in subs[(subs.days_to_renewal <= 45) & (subs.billing_cycle == "Annual")].itertuples():
        exc("BB", "Subscriptions", "Annual renewal due within 45 days", "Low", r.subscription_id, r.next_renewal_date, r.current_price,
            f"{r.vendor} renews {r.next_renewal_date:%Y-%m-%d} (${r.current_price:,.0f})", "Confirm renewal or cancel")


# ============================================================================ expenses
def expense_exceptions():
    ex = load("stg_expenses", parse_dates=["txn_date"])
    ex["spend"] = -ex.amount
    for r in ex[ex.needs_review].itertuples():
        exc(r.entity_id, "Expenses", "Uncategorized expense", "Low", r.expense_id, r.txn_date, r.spend,
            f"'{r.description}' matched no categorization rule; defaulted to 6099", "Assign category / add rule")
    pnl = ex[(ex.treatment == "pnl") & (ex.spend > 0)]
    routine = {"6010", "6000"}
    med = pnl.groupby(["entity_id", "account_code"]).spend.median()
    freq = pnl.groupby(["entity_id", "description"]).expense_id.transform("count")
    for r, f in zip(pnl.itertuples(), freq):
        m = med.get((r.entity_id, r.account_code), 0)
        if r.account_code not in routine and f <= 2 and r.spend >= 2500 and r.spend > 3 * m:
            exc(r.entity_id, "Expenses", "High-value expense", "Medium", r.expense_id, r.txn_date, r.spend,
                f"'{r.description}' ${r.spend:,.2f} is {r.spend / m:,.1f}x the typical {r.account_code} transaction", "Confirm approval and coding")
    e2 = pnl.sort_values("txn_date")
    for (ent, desc, amt), g in e2.groupby(["entity_id", "description", "spend"]):
        d = g.txn_date.sort_values().diff().dt.days
        for idx in d[d <= 5].index:
            r = g.loc[idx]
            exc(ent, "Expenses", "Possible duplicate vendor charge", "High", r.expense_id, r.txn_date, r.spend,
                f"'{desc}' ${amt:,.2f} charged twice within {int(d[idx])} days", "Confirm with vendor; request refund")


def main():
    print("Reconciliation and audit")
    EXC.clear()
    st, pay = match_customer_payments()
    supplier_and_payouts(st)
    beauty_brand_audits()
    expense_exceptions()
    log = pd.DataFrame(EXC).sort_values(["entity_id", "txn_date", "area"]).reset_index(drop=True)
    log.insert(0, "exception_id", [f"EX{i + 1:05d}" for i in range(len(log))])
    save(log, "exception_log")
    print(log.groupby(["entity_id", "exception_type"]).agg(n=("exception_id", "count"), amount=("amount", "sum")).round(2).to_string())


if __name__ == "__main__":
    main()
