"""The generator plants known problems (data/raw/shared/scenario_manifest.json).
These tests prove the reconciliation finds every one of them."""
import pandas as pd


def types(exc, entity, etype):
    return exc[(exc.entity_id == entity) & (exc.exception_type == etype)]


def test_square_duplicate_export_rows_are_excluded(load, manifest, exceptions):
    pay = load("recon_ar_payment_matches")
    n = (pay.match_status == "Duplicate export row - excluded").sum()
    assert n == manifest["appliance_repair"]["square_duplicate_export_rows"]
    assert len(types(exceptions, "AR", "Duplicate export row")) == n


def test_unidentified_deposits_stay_unmatched(load):
    pay = load("recon_ar_payment_matches")
    unk = pay[pay.source_txn_id.str.startswith("ZLX")]
    assert len(unk) == 6 and (unk.match_status == "Unmatched").all()


def test_most_payments_match(load):
    pay = load("recon_ar_payment_matches")
    real = pay[(pay.txn_type == "Payment") & (pay.match_status != "Duplicate export row - excluded")]
    rate = real.match_status.str.startswith("Matched").mean()
    assert rate > 0.995, rate


def test_double_payments_detected(load, manifest):
    pay = load("recon_ar_payment_matches")
    assert (pay.match_status == "Matched - overpayment").sum() >= manifest["appliance_repair"]["double_paid_invoices"]


def test_refunds_linked_to_invoices(load, manifest):
    pay = load("recon_ar_payment_matches")
    rf = pay[pay.match_status == "Refund"]
    assert len(rf) == manifest["appliance_repair"]["refunded_invoices"]
    assert rf.matched_invoice.str.startswith("HCP-").all()


def test_cash_deposit_shortages(manifest, exceptions):
    assert len(types(exceptions, "AR", "Cash deposit shortage")) == manifest["appliance_repair"]["cash_deposit_shortages"]


def test_voided_invoices_carry_no_balance(load):
    inv = load("recon_ar_invoice_status")
    v = inv[inv.invoice_status == "Void"]
    assert len(v) == 18 and (v.open_balance == 0).all() and (v.payment_status == "Void").all()


def test_partial_payments_leave_open_balances(load):
    inv = load("recon_ar_invoice_status")
    p = inv[inv.payment_status == "Partially paid"]
    assert len(p) > 0 and (p.open_balance > 0).all() and (p.applied > 0).all()


def test_write_off_rule(load):
    inv = load("recon_ar_invoice_status", parse_dates=["invoice_date", "write_off_date"])
    w = inv[inv.write_off_amount > 0]
    assert (w.customer_type == "Residential").all()
    assert ((w.write_off_date - w.invoice_date).dt.days >= 120).all()
    assert (inv.ar_balance >= -0.01).all()


def test_supplier_overbilling_found(manifest, exceptions):
    m = manifest["appliance_repair"]["supplier_overbilled_invoice"]
    e = types(exceptions, "AR", "Supplier invoice variance")
    assert list(e.record_id) == [m["supplier_invoice_no"]]
    assert abs(e.amount.iloc[0] - m["overbilled_amount"]) < 0.01


def test_supplier_duplicate_payment_found(manifest, exceptions):
    m = manifest["appliance_repair"]["supplier_duplicate_payment"]
    e = types(exceptions, "AR", "Duplicate supplier payment")
    assert list(e.record_id) == [m["supplier_invoice_no"]]
    assert abs(e.amount.iloc[0] - m["amount"]) < 0.01


def test_technician_overpayment_found(manifest, exceptions):
    e = types(exceptions, "AR", "Payout does not match commission")
    assert len(e) == 1 and e.detail.iloc[0].startswith("T04") and abs(e.amount.iloc[0] - 640) < 0.01


def test_duplicate_vendor_charge_found(exceptions):
    e = types(exceptions, "AR", "Possible duplicate vendor charge")
    assert len(e) == 1 and "HOUSECALL PRO" in e.detail.iloc[0]


def test_creator_invoice_issues_found(manifest, exceptions):
    expected = {i["creator_invoice_no"] for i in manifest["beauty_brand"]["creator_invoice_issues"]}
    found = set(exceptions[(exceptions.entity_id == "BB") & exceptions.exception_type.isin(
        ["Creator invoice audit failure", "Duplicate creator invoice"])].record_id)
    assert found == expected


def test_overdue_creator_invoice(manifest, exceptions):
    e = types(exceptions, "BB", "Creator invoice overdue")
    assert manifest["beauty_brand"]["creator_overdue_invoice"] in set(e.record_id)


def test_leaked_code_flagged_only_for_that_creator(manifest, exceptions):
    e = types(exceptions, "BB", "Creator code used with no recent content")
    assert len(e) > 0 and set(e.record_id.str[:4]) == {manifest["beauty_brand"]["leaked_code"]["creator_id"]}


def test_3pl_overbilling(load, manifest):
    t = load("recon_bb_tpl_invoices")
    bad = t[t.variance.abs() > 1]
    assert list(bad.tpl_invoice_no) == [manifest["beauty_brand"]["tpl_overbilling"]["tpl_invoice_no"]]
    assert (bad.orders_billed - bad.orders_shipped).iloc[0] == 210


def test_shopify_payouts_reconcile(load):
    p = load("recon_bb_shopify_payouts")
    assert set(p.status) <= {"Reconciled", "In transit"}


def test_subscription_findings(exceptions):
    assert len(types(exceptions, "BB", "Charged after cancellation")) == 2
    d = types(exceptions, "BB", "Duplicate subscription charge")
    assert len(d) == 1 and "Klaviyo" in d.detail.iloc[0]
    r = types(exceptions, "BB", "Annual renewal due within 45 days")
    assert {"SUB03", "SUB07"} == set(r.record_id)
    u = types(exceptions, "BB", "Unused seats")
    assert {"SUB03", "SUB06"} == set(u.record_id)
