"""Excel workbooks: formulas evaluate (cached values written by LibreOffice recalculation)
and agree with the Python pipeline for the default selections."""
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

XL = Path(__file__).resolve().parents[1] / "excel"


@pytest.fixture(scope="module")
def kpi_wb():
    return load_workbook(XL / "Finance_KPI_Dashboard.xlsx", data_only=True)


@pytest.fixture(scope="module")
def rec_wb():
    return load_workbook(XL / "Payment_Reconciliation.xlsx", data_only=True)


@pytest.fixture(scope="module")
def wk_wb():
    return load_workbook(XL / "Weekly_PnL_Report.xlsx", data_only=True)


def test_no_formula_errors_in_any_workbook():
    for f in XL.glob("*.xlsx"):
        wb = load_workbook(f, data_only=True)
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    assert not (isinstance(c.value, str) and c.value.startswith("#") and c.value.endswith(("!", "?", "A"))), f"{f.name}!{ws.title}!{c.coordinate}={c.value}"


def test_workbooks_contain_live_formulas():
    for f in XL.glob("*.xlsx"):
        wb = load_workbook(f)
        n = sum(1 for ws in wb.worksheets for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
        assert n > 500, (f.name, n)


def test_dashboard_matches_pipeline(kpi_wb, load):
    d = kpi_wb["Dashboard"]
    assert d["B4"].value == "All entities" and d["B5"].value == "Nov 2026"
    k = load("kpi_monthly")
    nov = k[k.month == "2026-11-01"]
    assert abs(d["A10"].value - nov.revenue.sum()) < 0.05
    assert abs(d["G10"].value - nov.operating_profit.sum()) < 0.05
    assert abs(d["A13"].value - nov.cash.sum()) < 0.05


def test_technician_tab_matches_pipeline(kpi_wb, load):
    t = kpi_wb["Technicians"]
    tm = load("technician_monthly")
    sel = tm[(tm.month >= "2026-06-01") & (tm.month <= "2026-11-01")]
    total_row = next(r for r in range(8, 40) if t.cell(row=r, column=1).value == "Total")
    assert abs(t.cell(row=total_row, column=9).value - sel.gross_profit.sum()) < 0.05


def test_ar_rollforward_reconciles(rec_wb, load):
    s = rec_wb["Summary"]
    assert s["B14"].value == "RECONCILED"
    b = load("balances_monthly")
    ar = b[(b.entity_id == "AR") & (b.month_end == "2026-11-30")].accounts_receivable.iloc[0]
    assert abs(s["B12"].value - ar) < 0.05
    assert s["C31"].value == "TIES"


def test_excel_creator_audit_matches_python(rec_wb, manifest):
    ws = rec_wb["Creator Audit"]
    flagged = {ws.cell(row=r, column=1).value for r in range(2, ws.max_row + 1) if ws.cell(row=r, column=19).value not in ("OK", None)}
    assert flagged == {i["creator_invoice_no"] for i in manifest["beauty_brand"]["creator_invoice_issues"]}


def test_excel_supplier_checks(rec_wb, manifest):
    ws = rec_wb["Supplier AP"]
    status = {ws.cell(row=r, column=1).value: ws.cell(row=r, column=14).value for r in range(2, ws.max_row + 1)}
    assert status[manifest["appliance_repair"]["supplier_overbilled_invoice"]["supplier_invoice_no"]] == "VARIANCE - DISPUTE"
    assert status[manifest["appliance_repair"]["supplier_duplicate_payment"]["supplier_invoice_no"]] == "DUPLICATE PAYMENT"


def test_weekly_pnl_matches_pipeline(wk_wb, load):
    ws = wk_wb["Weekly P&L"]
    wk = pd.Timestamp(ws["F5"].value)
    op_row = next(r for r in range(8, 80) if ws.cell(row=r, column=1).value == "OPERATING PROFIT")
    w = load("pnl_weekly")
    assert abs(ws.cell(row=op_row, column=2).value - w[w.week_start == wk.strftime("%Y-%m-%d")].amount.sum()) < 0.05


def test_monthly_pnl_total_matches(wk_wb, load):
    ws = wk_wb["Monthly P&L"]
    op_row = next(r for r in range(8, 80) if ws.cell(row=r, column=1).value == "OPERATING PROFIT")
    k = load("kpi_monthly")
    assert abs(ws.cell(row=op_row, column=14).value - k[k.month.str.startswith("2026")].operating_profit.sum()) < 0.05


def test_technician_page_matches_job_data(wk_wb):
    """Technician Page (default technician, default week) equals job_profitability.csv."""
    tp = wk_wb["Technician Page"]
    tech = tp["F4"].value
    wk = pd.Timestamp(tp["B5"].value)
    jp = pd.read_csv(XL.parent / "data" / "processed" / "job_profitability.csv", parse_dates=["invoice_date"])
    j = jp[(jp.tech_id == tech) & (jp.invoice_date >= wk) & (jp.invoice_date < wk + pd.Timedelta(days=7))]
    assert tp["B8"].value == len(j)
    assert tp["B9"].value == pytest.approx(j.revenue.sum(), abs=0.05)
    assert tp["B12"].value == pytest.approx(j.gross_profit.sum(), abs=0.05)


def test_weekly_cash_flow_ties_to_month_end_cash(wk_wb):
    """Closing cash of the last full week + cash on 30 Nov 2026 = month-end cash in the balance sheet."""
    cf = wk_wb["Weekly Cash Flow"]
    hdr = [c.value for c in cf[7]]
    closing = cf.cell(row=20, column=hdr.index("Closing cash") + 1).value
    cash = pd.read_csv(XL.parent / "data" / "processed" / "fact_cash.csv", parse_dates=["cash_date"])
    after = cash[cash.cash_date > pd.Timestamp(cf["B5"].value) + pd.Timedelta(days=6)]
    after = after[after.cash_date <= "2026-11-30"].amount.sum()
    bal = pd.read_csv(XL.parent / "data" / "processed" / "balances_monthly.csv")
    month_end = bal[bal.month == "2026-11-01"].cash.sum()
    assert closing + after == pytest.approx(month_end, abs=1.0)
