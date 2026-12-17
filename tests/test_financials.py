"""Financial integrity: statements tie out, definitions are applied consistently."""
import numpy as np
import pandas as pd


def test_balance_sheet_proof_every_month(load):
    b = load("balances_monthly")
    assert b.balance_check_difference.abs().max() <= 1.0


def test_cash_roll_forward(load):
    b = load("balances_monthly")
    cash = load("fact_cash", parse_dates=["cash_date"])
    opening = {"AR": 85000.0, "BB": 120000.0}
    for r in b.itertuples():
        moved = cash[(cash.entity_id == r.entity_id) & (cash.cash_date <= pd.Timestamp(r.month_end))].amount.sum()
        assert abs(opening[r.entity_id] + moved - r.cash) < 0.5


def test_gross_and_operating_profit_definitions(load):
    k = load("kpi_monthly")
    assert np.allclose(k.gross_profit, k.revenue - k.direct_costs, atol=0.01)
    assert np.allclose(k.operating_profit, k.gross_profit - k.operating_expenses, atol=0.01)


def test_weekly_equals_monthly(load):
    w, m = load("pnl_weekly"), load("pnl_monthly")
    for e in ("AR", "BB"):
        assert abs(w[w.entity_id == e].amount.sum() - m[m.entity_id == e].amount.sum()) < 1


def test_job_profit_ties_to_technician_and_location(load):
    j, t, l = load("job_profitability"), load("technician_monthly"), load("location_monthly")
    assert abs(j.gross_profit.sum() + load("fact_gl").query("entity_id=='AR' and account_code==4095").amount.sum() - t.gross_profit.sum()) < 1
    assert abs(t.gross_profit.sum() - l.gross_profit.sum()) < 1


def test_location_pnl_allocates_all_opex(load):
    l, k = load("location_monthly"), load("kpi_monthly")
    ar = k[k.entity_id == "AR"]
    gl = load("fact_gl")
    # location operating profit + unallocated GL lines (fees, bad debt are company-level) = company operating profit
    company = ar.operating_profit.sum()
    unalloc = gl[(gl.entity_id == "AR") & (gl.account_code.astype(str).isin(["5120"]) | (gl.account_code.astype(str) == "5000") & (gl.source == "Supplier freight"))].amount.sum()
    assert abs(l.location_operating_profit.sum() + unalloc - company) < 5


def test_product_pnl_ties_to_bb_gross_profit(load):
    p, k = load("product_monthly"), load("kpi_monthly")
    gl = load("fact_gl")
    storage = gl[(gl.entity_id == "BB") & (gl.source == "3PL storage")].amount.sum()
    writeoff = gl[(gl.entity_id == "BB") & (gl.account_code.astype(str) == "5105")].amount.sum()
    bb = k[k.entity_id == "BB"].gross_profit.sum()
    assert abs(p.gross_profit.sum() + storage + writeoff - bb) < 5


def test_creator_cost_matches_gl(load):
    c, gl = load("creator_monthly"), load("fact_gl")
    g = -gl[(gl.entity_id == "BB") & (gl.account_code.astype(str) == "6060") & (gl.creator_id != "")].amount.sum()
    assert abs(c.creator_cost.sum() - g) < 1


def test_budget_covers_fy2025_and_fy2026_only(load):
    b = load("fact_budget", parse_dates=["month"])
    assert set(b.month.dt.year) == {2025, 2026}


def test_cash_vs_accrual_differ_for_beauty_brand(load):
    """Inventory is bought ahead of sales and payouts lag orders, so monthly cash flow and profit diverge."""
    k = load("kpi_monthly")
    bb = k[k.entity_id == "BB"]
    assert (bb.operating_profit - bb.net_cash_flow).abs().max() > 15000
