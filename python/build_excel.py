"""
Step 6 of the pipeline: build the Excel workbooks from data/processed.

  excel/Finance_KPI_Dashboard.xlsx   interactive KPI dashboard (entity + month selectors)
  excel/Weekly_PnL_Report.xlsx       weekly P&L, 13-week trend, monthly P&L, budget vs actual
  excel/Payment_Reconciliation.xlsx  November 2026 close: invoice/payment matching, AR roll-forward,
                                     supplier, payout, creator-invoice and subscription audits

Data tabs hold the pipeline output; every number on a report tab is an Excel formula
(SUMIFS, COUNTIFS, INDEX/MATCH, EDATE...) so the workbooks recalculate when a selector or
a data row changes. Functions are limited to ones that also work in Google Sheets.
After building, run the LibreOffice recalculation (python python/build_excel.py does it)
so cached values are present for viewers and for tests/test_excel.py.

ALL DATA IS SYNTHETIC.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "excel"
AS_OF = pd.Timestamp("2026-11-30")
RECALC = Path("/mnt/skills/public/xlsx/scripts/recalc.py")

FONT = "Arial"
NAVY, TEAL, GREY, LIGHT = "1F2A44", "0F766E", "6B7280", "F3F4F6"
F_TITLE = Font(name=FONT, size=16, bold=True, color=NAVY)
F_SUB = Font(name=FONT, size=10, italic=True, color=GREY)
F_H = Font(name=FONT, size=10, bold=True, color="FFFFFF")
F_B = Font(name=FONT, size=10)
F_BOLD = Font(name=FONT, size=10, bold=True)
F_INPUT = Font(name=FONT, size=10, bold=True, color="0000FF")
F_LINK = Font(name=FONT, size=10, color="008000")
F_KPI = Font(name=FONT, size=18, bold=True, color=NAVY)
F_KPI_L = Font(name=FONT, size=9, color=GREY)
FILL_H = PatternFill("solid", fgColor=NAVY)
FILL_IN = PatternFill("solid", fgColor="FFFF00")
FILL_TILE = PatternFill("solid", fgColor=LIGHT)
FILL_SEC = PatternFill("solid", fgColor="E5E7EB")
RED_F = PatternFill("solid", fgColor="FDE2E2")
GRN_F = PatternFill("solid", fgColor="DCFCE7")
AMB_F = PatternFill("solid", fgColor="FEF3C7")
THIN = Side(style="thin", color="D1D5DB")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
USD = '$#,##0;($#,##0);"-"'
USD2 = '$#,##0.00;($#,##0.00);"-"'
PCT = '0.0%;(0.0%);"-"'
NUM = '#,##0;(#,##0);"-"'
DT = "yyyy-mm-dd"
MON = "mmm yyyy"
ENTITY_LABELS = [("All entities", "*"), ("Northpoint Appliance Repair", "AR"), ("Fernwell Beauty Co.", "BB")]


def load(name, **kw):
    return pd.read_csv(PROC / f"{name}.csv", keep_default_na=False, low_memory=False, **kw)


# ----------------------------------------------------------------------------- helpers
def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = F_TITLE
    if sub:
        ws["A2"] = sub
        ws["A2"].font = F_SUB
    ws.sheet_view.showGridLines = False


def header(ws, row, col, labels, widths=None):
    for i, l in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=l)
        c.font, c.fill, c.alignment, c.border = F_H, FILL_H, Alignment(horizontal="center", vertical="center", wrap_text=True), BOX
        if widths:
            ws.column_dimensions[get_column_letter(col + i)].width = widths[i]


def write_table(ws, df: pd.DataFrame, name: str, formats: dict | None = None, start_row=1, widths=None):
    """Write a dataframe as an Excel Table (filterable). Returns (first_data_row, last_row)."""
    formats = formats or {}
    cols = list(df.columns)
    for j, c in enumerate(cols, start=1):
        cell = ws.cell(row=start_row, column=j, value=c)
        cell.font, cell.fill, cell.alignment = F_H, FILL_H, Alignment(horizontal="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(c, max(10, min(40, len(str(c)) + 4)))
    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for j, v in enumerate(row, start=1):
            if isinstance(v, float) and np.isnan(v):
                v = None
            elif isinstance(v, pd.Timestamp):
                v = v.to_pydatetime()
            elif isinstance(v, (np.integer,)):
                v = int(v)
            elif isinstance(v, (np.floating,)):
                v = float(v)
            elif isinstance(v, (np.bool_,)):
                v = bool(v)
            c = ws.cell(row=i, column=j, value=v)
            c.font = F_B
            f = formats.get(cols[j - 1])
            if f:
                c.number_format = f
    last = start_row + len(df)
    ref = f"A{start_row}:{get_column_letter(len(cols))}{max(last, start_row + 1)}"
    t = Table(displayName=name, ref=ref)
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(t)
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    return start_row + 1, last


def col_range(sheet, col_letter, first, last):
    return f"'{sheet}'!${col_letter}${first}:${col_letter}${last}" if " " in sheet else f"{sheet}!${col_letter}${first}:${col_letter}${last}"


def input_cell(ws, ref, value, fmt=None, note=None):
    c = ws[ref]
    c.value = value
    c.font, c.fill, c.border = F_INPUT, FILL_IN, BOX
    if fmt:
        c.number_format = fmt
    if note:
        c.comment = Comment(note, "pipeline")


def tile(ws, row, col, label, formula, fmt, width_cols=2):
    ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + width_cols - 1)
    ws.merge_cells(start_row=row + 1, start_column=col, end_row=row + 1, end_column=col + width_cols - 1)
    l = ws.cell(row=row, column=col, value=label)
    l.font, l.fill, l.alignment = F_KPI_L, FILL_TILE, Alignment(horizontal="left", indent=1)
    v = ws.cell(row=row + 1, column=col, value=formula)
    v.font, v.fill, v.number_format, v.alignment = F_KPI, FILL_TILE, fmt, Alignment(horizontal="left", indent=1)
    for r in (row, row + 1):
        for cc in range(col, col + width_cols):
            ws.cell(row=r, column=cc).fill = FILL_TILE


def lists_sheet(wb, months):
    ls = wb.create_sheet("Lists")
    title(ls, "Lists (drop-down sources)")
    header(ls, 3, 1, ["Entity label", "Entity code"], [30, 14])
    for i, (l, c) in enumerate(ENTITY_LABELS, start=4):
        ls.cell(row=i, column=1, value=l).font = F_B
        ls.cell(row=i, column=2, value=c).font = F_B
    header(ls, 3, 4, ["Month label", "Month start"], [14, 14])
    for i, m in enumerate(months, start=4):
        ls.cell(row=i, column=4, value=m.strftime("%b %Y")).font = F_B
        c = ls.cell(row=i, column=5, value=m.to_pydatetime())
        c.number_format, c.font = DT, F_B
    return ls, 4, 3 + len(months)


def add_validation(ws, ref, formula, prompt):
    dv = DataValidation(type="list", formula1=formula, allow_blank=False, showDropDown=False)
    dv.promptTitle, dv.prompt = "Select", prompt
    dv.error, dv.errorTitle = "Pick a value from the list", "Invalid selection"
    ws.add_data_validation(dv)
    dv.add(ws[ref])


def readme(wb, title_text, lines):
    ws = wb.active
    ws.title = "README"
    title(ws, title_text, "Portfolio case study - ALL DATA IS SYNTHETIC (fictional businesses, people and amounts)")
    ws.column_dimensions["A"].width = 120
    r = 4
    for l in lines:
        c = ws.cell(row=r, column=1, value=l)
        c.font = F_BOLD if l.endswith(":") else F_B
        c.alignment = Alignment(wrap_text=True, vertical="top")
        r += 1
    ws.cell(row=r + 1, column=1, value="Colour key: blue text on yellow = input / selector you can change; black = formula; green = link to another tab.").font = F_SUB


def recalc(path: Path):
    if not RECALC.exists():
        print("  (LibreOffice recalculation script not found; open in Excel to calculate)")
        return None
    r = subprocess.run([sys.executable, str(RECALC), str(path), "180"], capture_output=True, text=True)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1] if r.stdout.strip().startswith("{") is False else r.stdout)
    except Exception:
        try:
            res = json.loads(r.stdout)
        except Exception:
            print(r.stdout[-2000:], r.stderr[-2000:])
            raise
    print(f"  recalculated {path.name}: {res.get('status')} formulas={res.get('total_formulas')} errors={res.get('total_errors')}")
    if res.get("status") != "success":
        print(json.dumps(res.get("error_summary"), indent=1)[:3000])
    return res


# ============================================================================= 1. KPI DASHBOARD
def build_kpi_dashboard():
    acc = load("dim_account", dtype={"account_code": str})
    pnl = load("pnl_monthly", dtype={"account_code": str}, parse_dates=["month"]).merge(acc[["account_code", "account_name", "pnl_section", "pnl_group"]], on="account_code")
    pnl = pnl[["entity_id", "month", "account_code", "account_name", "pnl_section", "pnl_group", "amount"]].sort_values(["entity_id", "month", "account_code"])
    bal = load("balances_monthly", parse_dates=["month"])[["entity_id", "month", "cash", "accounts_receivable", "platform_receivable", "inventory", "payables"]]
    bud = load("fact_budget", dtype={"account_code": str}, parse_dates=["month"]).merge(acc[["account_code", "pnl_section"]], on="account_code")
    bud = bud[["entity_id", "month", "account_code", "pnl_section", "budget_amount"]]
    tech = load("technician_monthly", parse_dates=["month"])[["tech_id", "location_id", "month", "jobs", "callbacks", "net_revenue", "parts_cost", "commission", "gross_profit"]]
    tnames = load("dim_technician").set_index("tech_id").tech_name
    loc = load("location_monthly", parse_dates=["month"])[["location_id", "month", "jobs", "net_revenue", "gross_profit", "rent", "vehicles_allocated", "overhead_allocated", "location_operating_profit"]]
    cre = load("creator_monthly", parse_dates=["month"])[["creator_id", "handle", "month", "videos_published", "views", "creator_cost", "attributed_orders", "attributed_net_revenue", "attributed_gross_profit"]]
    prod = load("product_monthly", parse_dates=["month"])[["product_sku", "month", "units", "net_revenue", "refunds", "gross_sales", "discounts", "gross_profit", "creator_cost", "contribution_profit"]]
    pnames = load("dim_product").set_index("sku").product_name
    exc = load("exception_log", parse_dates=["txn_date"])
    months = pd.date_range("2024-01-01", "2026-11-01", freq="MS")

    wb = Workbook()
    readme(wb, "Finance KPI Dashboard", [
        "What this workbook does:",
        "Executive view of two synthetic businesses: Northpoint Appliance Repair (field service, 3 locations, 12 technicians) and Fernwell Beauty Co. (DTC skincare brand with a creator program).",
        "Pick an entity and a month on the Dashboard tab. Every KPI, the 12-month trend, both charts, the P&L comparison and the exception summary recalculate from the data tabs.",
        "",
        "Tabs:",
        "Dashboard - KPI tiles, MoM and budget variance, 12-month trend with charts, P&L vs prior month and budget, exception summary.",
        "Technicians / Locations - service-business scorecards for any month range (data bars, colour scales, callback alerts).",
        "Creators & Products - creator ROI and product contribution for any month range.",
        "Exceptions - full reconciliation exception log with days-open formula and severity highlighting.",
        "Data_* - pipeline output (python/run_pipeline.py). Replace the rows, keep the headers, and every report tab updates.",
        "Definitions - KPI formulas, also documented in docs/financial-kpis.md and implemented identically in SQL and DAX.",
        "",
        "Conventions:",
        "P&L amounts are stored signed (revenue +, costs -) and shown with costs as positive numbers on report tabs.",
        "Accrual basis for the P&L; cash balance comes from the direct-method cash ledger. Receivables = unpaid invoices (appliance repair) and platform payouts in transit (beauty brand).",
        "Months are calendar months; the last closed month is November 2026.",
        "",
        "Refreshing:",
        "Re-run python/run_pipeline.py to regenerate the Data_* tabs, or connect the Data_* tables to data/processed/*.csv with the Power Query scripts in power-bi/power-query/.",
        "Not included: native PivotTables and slicers cannot be authored by the build script; the same summaries are formula-driven. Insert a PivotTable on tblPnL in Excel if you prefer pivots.",
    ])
    ls, lr1, lr2 = lists_sheet(wb, months)

    # ---- data tabs
    def data_tab(name, df, tname, fmts):
        ws = wb.create_sheet(name)
        a, b = write_table(ws, df, tname, fmts)
        return ws, a, b
    dp, p1, p2 = data_tab("Data_PnL", pnl, "tblPnL", {"month": DT, "amount": USD2})
    db, b1, b2 = data_tab("Data_Balances", bal, "tblBalances", {"month": DT, "cash": USD2, "accounts_receivable": USD2, "platform_receivable": USD2, "inventory": USD2, "payables": USD2})
    dbu, u1, u2 = data_tab("Data_Budget", bud, "tblBudget", {"month": DT, "budget_amount": USD2})
    dt_, t1, t2 = data_tab("Data_Tech", tech, "tblTech", {"month": DT, "net_revenue": USD2, "parts_cost": USD2, "commission": USD2, "gross_profit": USD2})
    dl, l1, l2 = data_tab("Data_Location", loc, "tblLocation", {"month": DT, **{c: USD2 for c in loc.columns[3:]}})
    dc, c1, c2 = data_tab("Data_Creator", cre, "tblCreator", {"month": DT, "views": NUM, "creator_cost": USD2, "attributed_net_revenue": USD2, "attributed_gross_profit": USD2})
    dpr, r1, r2 = data_tab("Data_Product", prod, "tblProduct", {"month": DT, **{c: USD2 for c in prod.columns[3:]}})

    P = lambda col: f"Data_PnL!${col}${p1}:${col}${p2}"
    B = lambda col: f"Data_Balances!${col}${b1}:${col}${b2}"
    U = lambda col: f"Data_Budget!${col}${u1}:${col}${u2}"

    # ---- Dashboard
    ws = wb.create_sheet("Dashboard", 1)
    title(ws, "Executive Finance Overview", "Synthetic data. Select an entity and month (yellow cells); everything below recalculates.")
    for col, w in zip("ABCDEFGHIJKLMN", [24, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14]):
        ws.column_dimensions[col].width = w
    ws["A4"], ws["A5"], ws["A6"] = "Entity", "Month", "Target operating margin"
    for r in (4, 5, 6):
        ws[f"A{r}"].font = F_BOLD
    input_cell(ws, "B4", "All entities", note="Drop-down: All entities / one business")
    input_cell(ws, "B5", "Nov 2026", note="Drop-down: any closed month Jan 2024 - Nov 2026")
    input_cell(ws, "B6", 0.12, PCT, note="Assumption used for margin highlighting (management target)")
    ws.merge_cells("B4:C4"); ws.merge_cells("B5:C5")
    add_validation(ws, "B4", f"=Lists!$A$4:$A$6", "Choose an entity")
    add_validation(ws, "B5", f"=Lists!$D${lr1}:$D${lr2}", "Choose a month")
    ws["E4"], ws["E5"] = "Entity code", "Month start"
    ws["F4"] = "=INDEX(Lists!$B$4:$B$6,MATCH(B4,Lists!$A$4:$A$6,0))"
    ws["F5"] = f"=INDEX(Lists!$E${lr1}:$E${lr2},MATCH(B5,Lists!$D${lr1}:$D${lr2},0))"
    ws["F5"].number_format = DT
    ws["G4"], ws["G5"] = "Prior month", "Prior year month"
    ws["H4"], ws["H5"] = "=EDATE(F5,-1)", "=EDATE(F5,-12)"
    for c in ("E4", "E5", "G4", "G5"):
        ws[c].font = F_SUB
    for c in ("F4", "F5", "H4", "H5"):
        ws[c].font = F_B
        ws[c].number_format = DT if c != "F4" else "@"

    def s(section, month_ref="$F$5"):
        return f'SUMIFS({P("G")},{P("A")},$F$4,{P("B")},{month_ref},{P("E")},"{section}")'

    def bud(section, month_ref="$F$5"):
        return f'SUMIFS({U("E")},{U("A")},$F$4,{U("B")},{month_ref},{U("D")},"{section}")'
    # calc block (row 30+ hidden helpers)
    ws["A8"] = "Headline KPIs"
    ws["A8"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    tile(ws, 9, 1, "Total revenue", f"={s('Revenue')}", USD)
    tile(ws, 9, 3, "Total expenses (direct + opex)", f"=-({s('Direct Costs')}+{s('Operating Expenses')})", USD)
    tile(ws, 9, 5, "Gross profit", f"={s('Revenue')}+{s('Direct Costs')}", USD)
    tile(ws, 9, 7, "Operating profit", f"={s('Revenue')}+{s('Direct Costs')}+{s('Operating Expenses')}", USD)
    tile(ws, 9, 9, "Operating margin", "=IFERROR(G10/A10,0)", PCT)
    tile(ws, 9, 11, "Gross margin", "=IFERROR(E10/A10,0)", PCT)
    tile(ws, 12, 1, "Cash balance (month end)", f"=SUMIFS({B('C')},{B('A')},$F$4,{B('B')},$F$5)", USD)
    tile(ws, 12, 3, "Receivables (AR + payouts in transit)", f"=SUMIFS({B('D')},{B('A')},$F$4,{B('B')},$F$5)+SUMIFS({B('E')},{B('A')},$F$4,{B('B')},$F$5)", USD)
    tile(ws, 12, 5, "Revenue MoM", f"=IFERROR(A10/{s('Revenue', '$H$4')}-1,0)", PCT)
    tile(ws, 12, 7, "Revenue vs prior year", f"=IFERROR(A10/{s('Revenue', '$H$5')}-1,0)", PCT)
    tile(ws, 12, 9, "Revenue vs budget", f"=IFERROR(A10/{bud('Revenue')}-1,0)", PCT)
    tile(ws, 12, 11, "Operating profit vs budget", f"=IFERROR(G10-({bud('Revenue')}+{bud('Direct Costs')}+{bud('Operating Expenses')}),0)", USD)
    ws["A14"] = "Budget exists for FY2025-FY2026 only; budget variances show 0 for 2024 months."
    ws["A14"].font = F_SUB
    # conditional formats on tiles
    for ref in ("E13", "G13", "I13", "K13"):
        ws.conditional_formatting.add(ref, CellIsRule(operator="lessThan", formula=["0"], font=Font(name=FONT, size=18, bold=True, color="B91C1C")))
        ws.conditional_formatting.add(ref, CellIsRule(operator="greaterThan", formula=["0"], font=Font(name=FONT, size=18, bold=True, color="15803D")))
    ws.conditional_formatting.add("I10", FormulaRule(formula=["I10<$B$6"], font=Font(name=FONT, size=18, bold=True, color="B91C1C")))
    ws.conditional_formatting.add("I10", FormulaRule(formula=["I10>=$B$6"], font=Font(name=FONT, size=18, bold=True, color="15803D")))
    ws.conditional_formatting.add("G10", CellIsRule(operator="lessThan", formula=["0"], font=Font(name=FONT, size=18, bold=True, color="B91C1C")))

    # ---- P&L comparison table
    ws["A16"] = "P&L - selected month vs prior month and budget"
    ws["A16"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(ws, 17, 1, ["Line", "Selected month", "Prior month", "MoM change", "MoM %", "Budget", "Var vs budget", "Var %"])
    lines = [("Revenue", "Revenue", 1), ("Direct costs", "Direct Costs", -1), ("Gross profit", None, 1),
             ("Operating expenses", "Operating Expenses", -1), ("Operating profit", None, 1)]
    for i, (lab, sec, sign) in enumerate(lines):
        r = 18 + i
        ws.cell(row=r, column=1, value=lab).font = F_BOLD if sec is None else F_B
        if sec:
            ws.cell(row=r, column=2, value=f"={sign}*{s(sec)}")
            ws.cell(row=r, column=3, value=f"={sign}*{s(sec, '$H$4')}")
            ws.cell(row=r, column=6, value=f"={sign}*{bud(sec)}")
        elif lab == "Gross profit":
            for c in (2, 3, 6):
                L = get_column_letter(c)
                ws.cell(row=r, column=c, value=f"={L}18-{L}19")
        else:
            for c in (2, 3, 6):
                L = get_column_letter(c)
                ws.cell(row=r, column=c, value=f"={L}20-{L}21")
        ws.cell(row=r, column=4, value=f"=B{r}-C{r}")
        ws.cell(row=r, column=5, value=f"=IFERROR(D{r}/ABS(C{r}),0)")
        ws.cell(row=r, column=7, value=f'=IF(F{r}=0,0,B{r}-F{r})')
        ws.cell(row=r, column=8, value=f"=IFERROR(G{r}/ABS(F{r}),0)")
        for c in range(1, 9):
            cell = ws.cell(row=r, column=c)
            cell.border = BOX
            if c > 1:
                cell.number_format = PCT if c in (5, 8) else USD
            if sec is None:
                cell.fill = FILL_SEC
                cell.font = F_BOLD
    # favourable = green: revenue/profit up, costs down
    for r, good_if_up in [(18, True), (19, False), (20, True), (21, False), (22, True)]:
        for col in ("D", "G"):
            ref = f"{col}{r}"
            up, down = (GRN_F, RED_F) if good_if_up else (RED_F, GRN_F)
            ws.conditional_formatting.add(ref, CellIsRule(operator="greaterThan", formula=["0"], fill=up))
            ws.conditional_formatting.add(ref, CellIsRule(operator="lessThan", formula=["0"], fill=down))

    # ---- 12-month trend helper + charts
    ws["A25"] = "12-month trend (ending selected month)"
    ws["A25"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(ws, 26, 1, ["Month", "Revenue", "Total expenses", "Operating profit", "Op margin", "Budget revenue", "Cash balance"])
    for i in range(12):
        r = 27 + i
        ws.cell(row=r, column=1, value=f"=EDATE($F$5,{i - 11})").number_format = MON
        mref = f"$A{r}"
        ws.cell(row=r, column=2, value=f"={s('Revenue', mref)}")
        ws.cell(row=r, column=3, value=f"=-({s('Direct Costs', mref)}+{s('Operating Expenses', mref)})")
        ws.cell(row=r, column=4, value=f"=B{r}-C{r}")
        ws.cell(row=r, column=5, value=f"=IFERROR(D{r}/B{r},0)")
        ws.cell(row=r, column=6, value=f"={bud('Revenue', mref)}")
        ws.cell(row=r, column=7, value=f"=SUMIFS({B('C')},{B('A')},$F$4,{B('B')},{mref})")
        for c in range(1, 8):
            ws.cell(row=r, column=c).border = BOX
            ws.cell(row=r, column=c).font = F_B
            if c > 1:
                ws.cell(row=r, column=c).number_format = PCT if c == 5 else USD
    ws.conditional_formatting.add("E27:E38", FormulaRule(formula=["E27<$B$6"], font=Font(name=FONT, color="B91C1C")))
    ch = LineChart()
    ch.title, ch.height, ch.width = "Revenue, expenses and budget", 7.5, 16
    ch.add_data(Reference(ws, min_col=2, max_col=3, min_row=26, max_row=38), titles_from_data=True)
    ch.add_data(Reference(ws, min_col=6, max_col=6, min_row=26, max_row=38), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=27, max_row=38))
    ch.y_axis.number_format = '$#,##0'
    ch.roundedCorners = False
    ch.legend.position = "b"; ch.legend.overlay = False
    ch.x_axis.delete = False; ch.y_axis.delete = False
    ch.x_axis.number_format = "mmm yy"
    ws.add_chart(ch, "I16")
    bc = BarChart()
    bc.title, bc.height, bc.width = "Operating profit by month", 7.5, 16
    bc.add_data(Reference(ws, min_col=4, max_col=4, min_row=26, max_row=38), titles_from_data=True)
    bc.set_categories(Reference(ws, min_col=1, min_row=27, max_row=38))
    bc.y_axis.number_format = '$#,##0'
    bc.roundedCorners = False
    bc.legend = None
    bc.x_axis.delete = False; bc.y_axis.delete = False
    bc.x_axis.number_format = "mmm yy"
    ws.add_chart(bc, "I32")

    # ---- exception summary
    exc_last = len(exc) + 1
    ws["A41"] = "Open reconciliation exceptions (all dates) for selected entity"
    ws["A41"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(ws, 42, 1, ["Area", "Open items", "High severity", "Amount"])
    areas = sorted(exc.area.unique())
    E = lambda col: f"Exceptions!${col}$2:${col}${exc_last}"
    for i, a in enumerate(areas):
        r = 43 + i
        ws.cell(row=r, column=1, value=a).font = F_B
        ws.cell(row=r, column=2, value=f'=COUNTIFS({E("B")},$F$4,{E("C")},A{r})').number_format = NUM
        ws.cell(row=r, column=3, value=f'=COUNTIFS({E("B")},$F$4,{E("C")},A{r},{E("E")},"High")').number_format = NUM
        ws.cell(row=r, column=4, value=f'=SUMIFS({E("H")},{E("B")},$F$4,{E("C")},A{r})').number_format = USD
        for c in range(1, 5):
            ws.cell(row=r, column=c).border = BOX
    end = 43 + len(areas) - 1
    ws.conditional_formatting.add(f"C43:C{end}", CellIsRule(operator="greaterThan", formula=["0"], fill=RED_F))
    ws.conditional_formatting.add(f"D43:D{end}", DataBarRule(start_type="min", end_type="max", color="F59E0B"))
    ws.freeze_panes = "A8"

    # ---- Technicians & Locations
    T = lambda col: f"Data_Tech!${col}${t1}:${col}${t2}"
    tw = wb.create_sheet("Technicians", 2)
    title(tw, "Technician & Location Scorecard - Northpoint Appliance Repair", "Synthetic data. Choose a month range; gross profit = revenue - parts - technician commission.")
    tw["A4"], tw["A5"] = "From month", "To month"
    input_cell(tw, "B4", "Jun 2026"); input_cell(tw, "B5", "Nov 2026")
    add_validation(tw, "B4", f"=Lists!$D${lr1}:$D${lr2}", "Start month")
    add_validation(tw, "B5", f"=Lists!$D${lr1}:$D${lr2}", "End month")
    tw["C4"] = f"=INDEX(Lists!$E${lr1}:$E${lr2},MATCH(B4,Lists!$D${lr1}:$D${lr2},0))"
    tw["C5"] = f"=INDEX(Lists!$E${lr1}:$E${lr2},MATCH(B5,Lists!$D${lr1}:$D${lr2},0))"
    tw["C4"].number_format = tw["C5"].number_format = DT
    tw["E4"], tw["E5"] = "Callback alert above", "Target gross margin"
    input_cell(tw, "F4", 0.05, PCT, "Callback-rate threshold for highlighting")
    input_cell(tw, "F5", 0.50, PCT, "Gross-margin target for highlighting")
    cols = ["Technician", "Name", "Location", "Jobs", "Callbacks", "Net revenue", "Parts cost", "Commission", "Gross profit", "Avg ticket", "GP per job", "Gross margin", "Callback rate"]
    header(tw, 7, 1, cols, [12, 18, 10, 9, 10, 14, 13, 13, 14, 11, 11, 12, 12])
    techs = load("dim_technician")
    for i, t in enumerate(techs.itertuples()):
        r = 8 + i
        crit = f'{T("A")},$A{r},{T("C")},">="&$C$4,{T("C")},"<="&$C$5'
        tw.cell(row=r, column=1, value=t.tech_id)
        tw.cell(row=r, column=2, value=t.tech_name)
        tw.cell(row=r, column=3, value=t.location_id)
        for c, col in zip(range(4, 10), "DEFGHI"):
            tw.cell(row=r, column=c, value=f"=SUMIFS({T(col)},{crit})")
        tw.cell(row=r, column=10, value=f"=IFERROR(F{r}/(D{r}-E{r}),0)")
        tw.cell(row=r, column=11, value=f"=IFERROR(I{r}/D{r},0)")
        tw.cell(row=r, column=12, value=f"=IFERROR(I{r}/F{r},0)")
        tw.cell(row=r, column=13, value=f"=IFERROR(E{r}/D{r},0)")
        for c in range(1, 14):
            cell = tw.cell(row=r, column=c)
            cell.font, cell.border = F_B, BOX
            cell.number_format = {4: NUM, 5: NUM, 12: PCT, 13: PCT}.get(c, USD if c >= 6 else "General")
    last = 8 + len(techs) - 1
    tot = last + 1
    tw.cell(row=tot, column=1, value="Total").font = F_BOLD
    for c in range(4, 10):
        L = get_column_letter(c)
        tw.cell(row=tot, column=c, value=f"=SUM({L}8:{L}{last})")
    tw.cell(row=tot, column=10, value=f"=IFERROR(F{tot}/(D{tot}-E{tot}),0)")
    tw.cell(row=tot, column=11, value=f"=IFERROR(I{tot}/D{tot},0)")
    tw.cell(row=tot, column=12, value=f"=IFERROR(I{tot}/F{tot},0)")
    tw.cell(row=tot, column=13, value=f"=IFERROR(E{tot}/D{tot},0)")
    for c in range(1, 14):
        cell = tw.cell(row=tot, column=c)
        cell.font, cell.fill, cell.border = F_BOLD, FILL_SEC, BOX
        cell.number_format = {4: NUM, 5: NUM, 12: PCT, 13: PCT}.get(c, USD if c >= 6 else "General")
    tw.conditional_formatting.add(f"I8:I{last}", DataBarRule(start_type="min", end_type="max", color="0F766E"))
    tw.conditional_formatting.add(f"L8:L{last}", FormulaRule(formula=[f"AND(D8>0,L8<$F$5)"], fill=RED_F))
    tw.conditional_formatting.add(f"M8:M{last}", FormulaRule(formula=[f"AND(D8>0,M8>$F$4)"], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))
    tw.conditional_formatting.add(f"J8:J{last}", ColorScaleRule(start_type="min", start_color="FDE2E2", end_type="max", end_color="DCFCE7"))
    # locations
    L_ = lambda col: f"Data_Location!${col}${l1}:${col}${l2}"
    lr = tot + 3
    tw.cell(row=lr - 1, column=1, value="Location P&L (rent direct; vehicles by technician count; other overhead by revenue share)").font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(tw, lr, 1, ["Location", "Name", "Jobs", "Net revenue", "Gross profit", "Rent", "Vehicles", "Overhead", "Operating profit", "Op margin"])
    locs = load("dim_location")
    for i, l in enumerate(locs.itertuples()):
        r = lr + 1 + i
        crit = f'{L_("A")},$A{r},{L_("B")},">="&$C$4,{L_("B")},"<="&$C$5'
        tw.cell(row=r, column=1, value=l.location_id)
        tw.cell(row=r, column=2, value=l.location_name)
        for c, col in zip(range(3, 10), "CDEFGHI"):
            tw.cell(row=r, column=c, value=f"=SUMIFS({L_(col)},{crit})")
        tw.cell(row=r, column=10, value=f"=IFERROR(I{r}/D{r},0)")
        for c in range(1, 11):
            cell = tw.cell(row=r, column=c)
            cell.font, cell.border = F_B, BOX
            cell.number_format = {3: NUM, 10: PCT}.get(c, USD if c >= 4 else "General")
    tw.conditional_formatting.add(f"I{lr + 1}:I{lr + 3}", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F))
    tw.conditional_formatting.add(f"J{lr + 1}:J{lr + 3}", ColorScaleRule(start_type="min", start_color="FDE2E2", end_type="max", end_color="DCFCE7"))
    tw.freeze_panes = "A8"

    # ---- Creators & Products
    C_ = lambda col: f"Data_Creator!${col}${c1}:${col}${c2}"
    R_ = lambda col: f"Data_Product!${col}${r1}:${col}${r2}"
    cw = wb.create_sheet("Creators & Products", 3)
    title(cw, "Creator & Product Performance - Fernwell Beauty Co.", "Synthetic data. Attributed revenue = orders using the creator's discount code (last-touch, code-based). It is not proof of incremental revenue.")
    cw["A4"], cw["A5"] = "From month", "To month"
    input_cell(cw, "B4", "Jan 2026"); input_cell(cw, "B5", "Nov 2026")
    add_validation(cw, "B4", f"=Lists!$D${lr1}:$D${lr2}", "Start month")
    add_validation(cw, "B5", f"=Lists!$D${lr1}:$D${lr2}", "End month")
    cw["C4"] = f"=INDEX(Lists!$E${lr1}:$E${lr2},MATCH(B4,Lists!$D${lr1}:$D${lr2},0))"
    cw["C5"] = f"=INDEX(Lists!$E${lr1}:$E${lr2},MATCH(B5,Lists!$D${lr1}:$D${lr2},0))"
    cw["C4"].number_format = cw["C5"].number_format = DT
    header(cw, 7, 1, ["Creator", "Handle", "Videos published", "Views", "Creator cost", "Attributed orders", "Attributed net revenue",
                      "Attributed gross profit", "Profit after creator cost", "Cost per video", "ROAS", "Creator ROI"],
           [10, 20, 11, 13, 13, 11, 15, 15, 15, 12, 9, 11])
    crs = load("dim_creator")
    for i, c in enumerate(crs.itertuples()):
        r = 8 + i
        crit = f'{C_("A")},$A{r},{C_("C")},">="&$C$4,{C_("C")},"<="&$C$5'
        cw.cell(row=r, column=1, value=c.creator_id)
        cw.cell(row=r, column=2, value=c.handle)
        for cc, col in zip(range(3, 9), "DEFGHI"):
            cw.cell(row=r, column=cc, value=f"=SUMIFS({C_(col)},{crit})")
        cw.cell(row=r, column=9, value=f"=H{r}-E{r}")
        cw.cell(row=r, column=10, value=f"=IFERROR(E{r}/C{r},0)")
        cw.cell(row=r, column=11, value=f"=IFERROR(G{r}/E{r},0)")
        cw.cell(row=r, column=12, value=f"=IFERROR(I{r}/E{r},0)")
        for cc in range(1, 13):
            cell = cw.cell(row=r, column=cc)
            cell.font, cell.border = F_B, BOX
            cell.number_format = {3: NUM, 4: NUM, 6: NUM, 11: '0.00"x"', 12: PCT}.get(cc, USD if cc >= 5 else "General")
    lastc = 8 + len(crs) - 1
    cw.conditional_formatting.add(f"L8:L{lastc}", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))
    cw.conditional_formatting.add(f"L8:L{lastc}", CellIsRule(operator="greaterThan", formula=["0"], fill=GRN_F))
    cw.conditional_formatting.add(f"I8:I{lastc}", DataBarRule(start_type="min", end_type="max", color="0F766E"))
    pr0 = lastc + 3
    cw.cell(row=pr0 - 1, column=1, value="Product P&L (order-level fulfilment, fees and shipping income allocated by line value)").font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(cw, pr0, 1, ["SKU", "Product", "Units", "Net revenue", "Gross profit", "Creator cost", "Contribution", "Contribution margin", "Refund rate"])
    prods = load("dim_product")
    for i, p in enumerate(prods.itertuples()):
        r = pr0 + 1 + i
        crit = f'{R_("A")},$A{r},{R_("B")},">="&$C$4,{R_("B")},"<="&$C$5'
        cw.cell(row=r, column=1, value=p.sku)
        cw.cell(row=r, column=2, value=p.product_name)
        cw.cell(row=r, column=3, value=f"=SUMIFS({R_('C')},{crit})")
        cw.cell(row=r, column=4, value=f"=SUMIFS({R_('D')},{crit})")
        cw.cell(row=r, column=5, value=f"=SUMIFS({R_('H')},{crit})")
        cw.cell(row=r, column=6, value=f"=SUMIFS({R_('I')},{crit})")
        cw.cell(row=r, column=7, value=f"=SUMIFS({R_('J')},{crit})")
        cw.cell(row=r, column=8, value=f"=IFERROR(G{r}/D{r},0)")
        cw.cell(row=r, column=9, value=f"=IFERROR(-SUMIFS({R_('E')},{crit})/(SUMIFS({R_('F')},{crit})+SUMIFS({R_('G')},{crit})),0)")
        for cc in range(1, 10):
            cell = cw.cell(row=r, column=cc)
            cell.font, cell.border = F_B, BOX
            cell.number_format = {3: NUM, 8: PCT, 9: PCT}.get(cc, USD if cc >= 4 else "General")
    pe = pr0 + len(prods)
    cw.conditional_formatting.add(f"H{pr0 + 1}:H{pe}", ColorScaleRule(start_type="num", start_value=-0.1, start_color="F87171", mid_type="num", mid_value=0.15, mid_color="FEF3C7", end_type="num", end_value=0.4, end_color="4ADE80"))
    cw.conditional_formatting.add(f"I{pr0 + 1}:I{pe}", CellIsRule(operator="greaterThan", formula=["0.05"], fill=RED_F))
    cw.freeze_panes = "A8"

    # ---- Exceptions
    xw = wb.create_sheet("Exceptions", 4)
    ex = exc.copy()
    ex["txn_date"] = pd.to_datetime(ex.txn_date)
    a, b = write_table(xw, ex, "tblExceptions", {"txn_date": DT, "amount": USD2},
                       widths={"detail": 70, "suggested_action": 34, "exception_type": 32, "area": 18})
    n = len(ex.columns)
    xw.cell(row=1, column=n + 1, value="days_open").font = F_H
    xw.cell(row=1, column=n + 1).fill = FILL_H
    xw["O1"] = "As-of date"; xw["O1"].font = F_BOLD
    input_cell(xw, "P1", AS_OF.to_pydatetime(), DT, "Report date for days-open")
    for r in range(a, b + 1):
        xw.cell(row=r, column=n + 1, value=f"=IF(G{r}=\"\",\"\",$P$1-G{r})").number_format = NUM
    xw.conditional_formatting.add(f"E{a}:E{b}", CellIsRule(operator="equal", formula=['"High"'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))
    xw.conditional_formatting.add(f"E{a}:E{b}", CellIsRule(operator="equal", formula=['"Medium"'], fill=AMB_F))

    # ---- Definitions
    dw = wb.create_sheet("Definitions")
    title(dw, "KPI definitions (identical in Python, SQL, Excel and DAX)")
    header(dw, 3, 1, ["KPI", "Definition"], [30, 110])
    defs = [("Revenue", "Accrual revenue net of discounts and refunds. Appliance repair: labor + service call fee + parts - discounts - refunds (sales tax excluded). Beauty: product sales + shipping income - discounts - returns (ex tax)."),
            ("Direct costs", "Appliance repair: parts (incl. supplier freight) + technician commission + payment processing fees. Beauty: product COGS + inventory write-offs + 3PL fulfilment and postage + payment/platform fees."),
            ("Gross profit / margin", "Revenue - direct costs; margin = gross profit / revenue."),
            ("Operating expenses", "Rent, salaries and payroll taxes, vehicles, insurance, software, advertising, creator content, samples, professional fees, one-off costs, bad debt, other."),
            ("Operating profit / margin", "Gross profit - operating expenses; margin = operating profit / revenue. No interest, depreciation or income tax in this case study."),
            ("Cash balance", "Opening cash + all direct-method cash movements to month end (cash basis, includes owner distributions and sales tax remitted)."),
            ("Receivables", "Appliance repair: invoice totals - applied payments - write-offs. Beauty: order totals - fees - refunds not yet paid out by Shopify / TikTok Shop."),
            ("Average ticket", "Revenue on paid jobs / jobs excluding warranty callbacks."),
            ("Callback rate", "Warranty callback jobs / all jobs for the technician and period."),
            ("Creator cost", "Contract fee per published video + commission on attributed net revenue (reversed on refunds)."),
            ("Attributed revenue", "Net revenue of orders that used the creator's discount code. Code-based last-touch attribution; it overstates when codes leak and understates halo effects."),
            ("Creator ROI", "(Attributed gross profit - creator cost) / creator cost."),
            ("Budget", "FY2025/FY2026 budget = prior-year actual for the same month and account x growth assumption (data/reference/budget_assumptions.csv) + planned one-off items.")]
    for i, (k, v) in enumerate(defs, start=4):
        dw.cell(row=i, column=1, value=k).font = F_BOLD
        c = dw.cell(row=i, column=2, value=v)
        c.font, c.alignment = F_B, Alignment(wrap_text=True, vertical="top")
        dw.row_dimensions[i].height = 30

    wb.move_sheet("Lists", offset=len(wb.sheetnames))
    wb.active = 1
    p = OUT / "Finance_KPI_Dashboard.xlsx"
    wb.save(p)
    return p


# ============================================================================= 2. WEEKLY P&L
def build_weekly_pnl():
    acc = load("dim_account", dtype={"account_code": str})
    w = load("pnl_weekly", dtype={"account_code": str}, parse_dates=["week_start"]).merge(acc[["account_code", "account_name", "pnl_section", "sort_order"]], on="account_code")
    w = w[["entity_id", "week_start", "account_code", "account_name", "pnl_section", "amount"]].sort_values(["entity_id", "week_start", "account_code"])
    m = load("pnl_monthly", dtype={"account_code": str}, parse_dates=["month"]).merge(acc[["account_code", "pnl_section"]], on="account_code")
    m = m[["entity_id", "month", "account_code", "pnl_section", "amount"]]
    bud = load("fact_budget", dtype={"account_code": str}, parse_dates=["month"]).merge(acc[["account_code", "pnl_section"]], on="account_code")[["entity_id", "month", "account_code", "pnl_section", "budget_amount"]]
    jp = load("job_profitability", parse_dates=["invoice_date"])
    jp["week_start"] = jp.invoice_date - pd.to_timedelta(jp.invoice_date.dt.weekday, unit="D")
    tw_ = jp.groupby(["tech_id", "location_id", "week_start"]).agg(jobs=("job_id", "count"), callbacks=("job_type", lambda s: (s == "Warranty Callback").sum()),
                                                                   revenue=("revenue", "sum"), parts_cost=("parts_cost", "sum"), commission=("commission", "sum"), gross_profit=("gross_profit", "sum")).reset_index()
    vol_a = jp.groupby("week_start").job_id.count().rename("volume").reset_index().assign(entity_id="AR")
    od = load("stg_bb_orders", parse_dates=["order_date"])
    od["week_start"] = od.order_date - pd.to_timedelta(od.order_date.dt.weekday, unit="D")
    vol_b = od.groupby("week_start").order_id.count().rename("volume").reset_index().assign(entity_id="BB")
    vol = pd.concat([vol_a, vol_b])[["entity_id", "week_start", "volume"]]
    weeks = sorted(w.week_start.unique())
    weeks = [pd.Timestamp(x) for x in weeks if pd.Timestamp(x) + pd.Timedelta(days=6) <= AS_OF]   # complete weeks only

    wb = Workbook()
    readme(wb, "Weekly & Monthly P&L Report", [
        "What this workbook does:",
        "Weekly management P&L for each business and combined, a 13-week trend, a full monthly P&L by account, and FY budget vs actual.",
        "Selectors (yellow) drive every report tab: entity (All / Appliance Repair / Beauty Brand), week, fiscal year.",
        "",
        "Weekly P&L method:",
        "Variable revenue and costs are recognised on their posting date. Fixed monthly costs (rent, salaries, insurance, software, professional fees) are spread evenly over the days of the month so weeks are comparable. Monthly totals are unchanged (tested).",
        "Weeks run Monday to Sunday. Only complete weeks up to Sunday 29 Nov 2026 are listed.",
        "",
        "Tabs: Weekly P&L, 13-Week Trend (with chart), Technician Weekly, Technician Page (one technician per page, pick from a drop-down), Weekly Cash Flow (cash basis, 13 weeks), Monthly P&L, Budget vs Actual, Data_* (pipeline output), Lists.",
        "Data source: python/run_pipeline.py -> data/processed/pnl_weekly.csv, pnl_monthly.csv, fact_budget.csv, job_profitability.csv.",
    ])
    ls = wb.create_sheet("Lists")
    title(ls, "Lists")
    header(ls, 3, 1, ["Entity label", "Entity code"], [30, 12])
    for i, (l, c) in enumerate(ENTITY_LABELS, start=4):
        ls.cell(row=i, column=1, value=l); ls.cell(row=i, column=2, value=c)
    header(ls, 3, 4, ["Week label", "Week start"], [22, 12])
    for i, wk in enumerate(weeks, start=4):
        ls.cell(row=i, column=4, value=f"Wk of {wk:%d %b %Y}")
        ls.cell(row=i, column=5, value=wk.to_pydatetime()).number_format = DT
    wl1, wl2 = 4, 3 + len(weeks)
    header(ls, 3, 7, ["Fiscal year"], [12])
    for i, y in enumerate(["2024", "2025", "2026"], start=4):
        ls.cell(row=i, column=7, value=int(y))

    def data_tab(name, df, tname, fmts):
        ws = wb.create_sheet(name)
        return write_table(ws, df, tname, fmts)
    a1, a2 = data_tab("Data_Weekly", w, "tblWeekly", {"week_start": DT, "amount": USD2})
    m1, m2 = data_tab("Data_Monthly", m, "tblMonthly", {"month": DT, "amount": USD2})
    b1, b2 = data_tab("Data_Budget", bud, "tblBudget", {"month": DT, "budget_amount": USD2})
    t1, t2 = data_tab("Data_TechWeekly", tw_, "tblTechWeekly", {"week_start": DT, "revenue": USD2, "parts_cost": USD2, "commission": USD2, "gross_profit": USD2})
    v1, v2 = data_tab("Data_Volume", vol, "tblVolume", {"week_start": DT})
    W = lambda c: f"Data_Weekly!${c}${a1}:${c}${a2}"
    M = lambda c: f"Data_Monthly!${c}${m1}:${c}${m2}"
    BU = lambda c: f"Data_Budget!${c}${b1}:${c}${b2}"
    TW = lambda c: f"Data_TechWeekly!${c}${t1}:${c}${t2}"
    V = lambda c: f"Data_Volume!${c}${v1}:${c}${v2}"

    # ---- Weekly P&L
    ws = wb.create_sheet("Weekly P&L", 1)
    title(ws, "Weekly P&L", "Synthetic data. Fixed monthly costs pro-rated by day.")
    for col, wd in zip("ABCDEFGHI", [34, 14, 14, 14, 14, 12, 12, 3, 30]):
        ws.column_dimensions[col].width = wd
    ws["A4"], ws["A5"] = "Entity", "Week"
    ws["A4"].font = ws["A5"].font = F_BOLD
    input_cell(ws, "B4", "All entities"); input_cell(ws, "B5", f"Wk of {weeks[-1]:%d %b %Y}")
    ws.merge_cells("B4:C4"); ws.merge_cells("B5:C5")
    add_validation(ws, "B4", "=Lists!$A$4:$A$6", "Entity")
    add_validation(ws, "B5", f"=Lists!$D${wl1}:$D${wl2}", "Week")
    ws["E4"], ws["E5"] = "Entity code", "Week start"
    ws["F4"] = "=INDEX(Lists!$B$4:$B$6,MATCH(B4,Lists!$A$4:$A$6,0))"
    ws["F5"] = f"=INDEX(Lists!$E${wl1}:$E${wl2},MATCH(B5,Lists!$D${wl1}:$D${wl2},0))"
    ws["F5"].number_format = DT
    header(ws, 7, 1, ["Line", "This week", "Prior week", "Change", "4-wk average", "% of revenue", "vs 4-wk avg"])
    r = 8
    sec_rows = {}
    order = acc.sort_values("sort_order")
    for sec in ["Revenue", "Direct Costs", "Operating Expenses"]:
        ws.cell(row=r, column=1, value=sec).font = F_BOLD
        ws.cell(row=r, column=1).fill = FILL_SEC
        r += 1
        first = r
        sign = 1 if sec == "Revenue" else -1
        for a in order[order.pnl_section == sec].itertuples():
            ws.cell(row=r, column=1, value=f"  {a.account_code} {a.account_name}").font = F_B
            def f(off):
                return f'{sign}*SUMIFS({W("F")},{W("A")},$F$4,{W("B")},$F$5-{off},{W("C")},"{a.account_code}")'
            ws.cell(row=r, column=2, value="=" + f(0))
            ws.cell(row=r, column=3, value="=" + f(7))
            ws.cell(row=r, column=5, value=f"=({f(7)}+{f(14)}+{f(21)}+{f(28)})/4")
            r += 1
        last = r - 1
        ws.cell(row=r, column=1, value=f"Total {sec.lower()}").font = F_BOLD
        for c in (2, 3, 5):
            L = get_column_letter(c)
            ws.cell(row=r, column=c, value=f"=SUM({L}{first}:{L}{last})")
        sec_rows[sec] = (first, last, r)
        for c in range(1, 8):
            ws.cell(row=r, column=c).fill = FILL_SEC
            ws.cell(row=r, column=c).font = F_BOLD
        r += 1
        if sec == "Direct Costs":
            ws.cell(row=r, column=1, value="GROSS PROFIT").font = F_BOLD
            for c in (2, 3, 5):
                L = get_column_letter(c)
                ws.cell(row=r, column=c, value=f"={L}{sec_rows['Revenue'][2]}-{L}{sec_rows['Direct Costs'][2]}")
            sec_rows["GP"] = (r, r, r)
            for c in range(1, 8):
                ws.cell(row=r, column=c).fill = PatternFill("solid", fgColor="CCFBF1")
                ws.cell(row=r, column=c).font = F_BOLD
            r += 2
    ws.cell(row=r, column=1, value="OPERATING PROFIT").font = F_BOLD
    for c in (2, 3, 5):
        L = get_column_letter(c)
        ws.cell(row=r, column=c, value=f"={L}{sec_rows['GP'][2]}-{L}{sec_rows['Operating Expenses'][2]}")
    op_row = r
    for c in range(1, 8):
        ws.cell(row=r, column=c).fill = PatternFill("solid", fgColor="CCFBF1")
        ws.cell(row=r, column=c).font = F_BOLD
    r += 1
    ws.cell(row=r, column=1, value="Operating margin").font = F_BOLD
    rev_row = sec_rows["Revenue"][2]
    for c in (2, 3, 5):
        L = get_column_letter(c)
        ws.cell(row=r, column=c, value=f"=IFERROR({L}{op_row}/{L}{rev_row},0)").number_format = PCT
    mr = r
    r += 1
    ws.cell(row=r, column=1, value="Jobs / orders").font = F_B
    ws.cell(row=r, column=2, value=f'=SUMIFS({V("C")},{V("A")},$F$4,{V("B")},$F$5)')
    ws.cell(row=r, column=3, value=f'=SUMIFS({V("C")},{V("A")},$F$4,{V("B")},$F$5-7)')
    ws.cell(row=r, column=5, value=f'=(SUMIFS({V("C")},{V("A")},$F$4,{V("B")},$F$5-7)+SUMIFS({V("C")},{V("A")},$F$4,{V("B")},$F$5-14)+SUMIFS({V("C")},{V("A")},$F$4,{V("B")},$F$5-21)+SUMIFS({V("C")},{V("A")},$F$4,{V("B")},$F$5-28))/4')
    vr = r
    for rr in range(8, r + 1):
        if ws.cell(row=rr, column=2).value is None:
            continue
        if rr not in (mr,):
            ws.cell(row=rr, column=4, value=f"=B{rr}-C{rr}")
            ws.cell(row=rr, column=6, value=f"=IFERROR(B{rr}/B${rev_row},0)" if rr != vr else None)
            ws.cell(row=rr, column=7, value=f"=IFERROR(B{rr}/E{rr}-1,0)")
        for c in range(1, 8):
            cell = ws.cell(row=rr, column=c)
            cell.border = BOX
            if c > 1 and rr != mr:
                cell.number_format = PCT if c in (6, 7) else (NUM if rr == vr else USD)
    # favourable/unfavourable highlighting on change column
    for (first, last, tot), good in [(sec_rows["Revenue"], True), (sec_rows["Direct Costs"], False), (sec_rows["Operating Expenses"], False)]:
        up, down = (GRN_F, RED_F) if good else (RED_F, GRN_F)
        rng = f"D{first}:D{tot}"
        ws.conditional_formatting.add(rng, CellIsRule(operator="greaterThan", formula=["0.5"], fill=up))
        ws.conditional_formatting.add(rng, CellIsRule(operator="lessThan", formula=["-0.5"], fill=down))
    ws.conditional_formatting.add(f"B{op_row}:E{op_row}", CellIsRule(operator="lessThan", formula=["0"], font=Font(name=FONT, bold=True, color="B91C1C")))
    ws.freeze_panes = "B8"

    # ---- 13-week trend
    tr = wb.create_sheet("13-Week Trend", 2)
    title(tr, "13-week trend", "Driven by the entity and week selected on the Weekly P&L tab.")
    tr["A4"] = "Entity"; tr["B4"] = "='Weekly P&L'!B4"; tr["B4"].font = F_LINK
    tr["A5"] = "Week ending"; tr["B5"] = "='Weekly P&L'!F5"; tr["B5"].font = F_LINK; tr["B5"].number_format = DT
    tr["C4"] = "='Weekly P&L'!F4"; tr["C4"].font = F_LINK
    header(tr, 7, 1, ["Week start", "Revenue", "Direct costs", "Gross profit", "Operating expenses", "Operating profit", "Op margin", "Jobs / orders"], [14, 14, 14, 14, 16, 15, 11, 13])
    for i in range(13):
        r = 8 + i
        tr.cell(row=r, column=1, value=f"=$B$5-{7 * (12 - i)}").number_format = DT
        def S(sec):
            return f'SUMIFS({W("F")},{W("A")},$C$4,{W("B")},$A{r},{W("E")},"{sec}")'
        tr.cell(row=r, column=2, value=f"={S('Revenue')}")
        tr.cell(row=r, column=3, value=f"=-{S('Direct Costs')}")
        tr.cell(row=r, column=4, value=f"=B{r}-C{r}")
        tr.cell(row=r, column=5, value=f"=-{S('Operating Expenses')}")
        tr.cell(row=r, column=6, value=f"=D{r}-E{r}")
        tr.cell(row=r, column=7, value=f"=IFERROR(F{r}/B{r},0)")
        tr.cell(row=r, column=8, value=f'=SUMIFS({V("C")},{V("A")},$C$4,{V("B")},$A{r})')
        for c in range(1, 9):
            cell = tr.cell(row=r, column=c)
            cell.border, cell.font = BOX, F_B
            if c > 1:
                cell.number_format = PCT if c == 7 else (NUM if c == 8 else USD)
    tr.conditional_formatting.add("F8:F20", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F))
    tr.conditional_formatting.add("B8:B20", DataBarRule(start_type="min", end_type="max", color="1F2A44"))
    lc = LineChart()
    lc.title, lc.height, lc.width = "Weekly revenue, gross profit and operating profit", 8, 20
    lc.add_data(Reference(tr, min_col=2, max_col=2, min_row=7, max_row=20), titles_from_data=True)
    lc.add_data(Reference(tr, min_col=4, max_col=4, min_row=7, max_row=20), titles_from_data=True)
    lc.add_data(Reference(tr, min_col=6, max_col=6, min_row=7, max_row=20), titles_from_data=True)
    lc.set_categories(Reference(tr, min_col=1, min_row=8, max_row=20))
    lc.y_axis.number_format = '$#,##0'; lc.x_axis.number_format = "dd mmm"
    lc.roundedCorners = False; lc.legend.position = "b"; lc.legend.overlay = False
    lc.x_axis.delete = False; lc.y_axis.delete = False
    tr.add_chart(lc, "J7")

    # ---- Technician weekly
    tk = wb.create_sheet("Technician Weekly", 3)
    title(tk, "Technician weekly profitability - Northpoint Appliance Repair", "Week selected on the Weekly P&L tab. Gross profit = revenue - parts - commission.")
    tk["A4"] = "Week start"; tk["B4"] = "='Weekly P&L'!F5"; tk["B4"].font = F_LINK; tk["B4"].number_format = DT
    header(tk, 6, 1, ["Technician", "Name", "Location", "Jobs", "Callbacks", "Revenue", "Parts", "Commission", "Gross profit", "Avg ticket", "GP / job", "Margin", "GP prior week", "WoW change"],
           [11, 18, 10, 8, 10, 13, 12, 12, 13, 11, 11, 10, 13, 12])
    techs = load("dim_technician")
    for i, t in enumerate(techs.itertuples()):
        r = 7 + i
        tk.cell(row=r, column=1, value=t.tech_id); tk.cell(row=r, column=2, value=t.tech_name); tk.cell(row=r, column=3, value=t.location_id)
        crit = f'{TW("A")},$A{r},{TW("C")},$B$4'
        for c, col in zip(range(4, 10), "DEFGHI"):
            tk.cell(row=r, column=c, value=f"=SUMIFS({TW(col)},{crit})")
        tk.cell(row=r, column=10, value=f"=IFERROR(F{r}/(D{r}-E{r}),0)")
        tk.cell(row=r, column=11, value=f"=IFERROR(I{r}/D{r},0)")
        tk.cell(row=r, column=12, value=f"=IFERROR(I{r}/F{r},0)")
        tk.cell(row=r, column=13, value=f'=SUMIFS({TW("I")},{TW("A")},$A{r},{TW("C")},$B$4-7)')
        tk.cell(row=r, column=14, value=f"=I{r}-M{r}")
        for c in range(1, 15):
            cell = tk.cell(row=r, column=c)
            cell.font, cell.border = F_B, BOX
            cell.number_format = {4: NUM, 5: NUM, 12: PCT}.get(c, USD if c >= 6 else "General")
    le = 7 + len(techs) - 1
    tk.conditional_formatting.add(f"N7:N{le}", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F))
    tk.conditional_formatting.add(f"N7:N{le}", CellIsRule(operator="greaterThan", formula=["0"], fill=GRN_F))
    tk.conditional_formatting.add(f"E7:E{le}", CellIsRule(operator="greaterThan", formula=["1"], fill=AMB_F))
    tk.conditional_formatting.add(f"I7:I{le}", DataBarRule(start_type="min", end_type="max", color="0F766E"))

    # ---- Monthly P&L
    mp = wb.create_sheet("Monthly P&L", 4)
    title(mp, "Monthly P&L by account", "Accrual basis. Select entity and fiscal year.")
    mp["A4"], mp["A5"] = "Entity", "Fiscal year"
    input_cell(mp, "B4", "All entities"); input_cell(mp, "B5", 2026)
    add_validation(mp, "B4", "=Lists!$A$4:$A$6", "Entity")
    add_validation(mp, "B5", "=Lists!$G$4:$G$6", "Fiscal year")
    mp["C4"] = "=INDEX(Lists!$B$4:$B$6,MATCH(B4,Lists!$A$4:$A$6,0))"
    mp.column_dimensions["A"].width = 36
    header(mp, 7, 1, ["Account"] + [f"=DATE($B$5,{k},1)" for k in range(1, 13)] + ["Total"], [36] + [12] * 13)
    for k in range(2, 14):
        mp.cell(row=7, column=k).number_format = "mmm yy"
    r = 8
    msec = {}
    for sec in ["Revenue", "Direct Costs", "Operating Expenses"]:
        mp.cell(row=r, column=1, value=sec).font = F_BOLD
        for c in range(1, 15):
            mp.cell(row=r, column=c).fill = FILL_SEC
        r += 1
        first = r
        sign = 1 if sec == "Revenue" else -1
        for a in order[order.pnl_section == sec].itertuples():
            mp.cell(row=r, column=1, value=f"  {a.account_code} {a.account_name}").font = F_B
            for k in range(2, 14):
                L = get_column_letter(k)
                mp.cell(row=r, column=k, value=f'={sign}*SUMIFS({M("E")},{M("A")},$C$4,{M("B")},{L}$7,{M("C")},"{a.account_code}")')
            mp.cell(row=r, column=14, value=f"=SUM(B{r}:M{r})")
            r += 1
        mp.cell(row=r, column=1, value=f"Total {sec.lower()}").font = F_BOLD
        for k in range(2, 15):
            L = get_column_letter(k)
            mp.cell(row=r, column=k, value=f"=SUM({L}{first}:{L}{r - 1})")
            mp.cell(row=r, column=k).font = F_BOLD
            mp.cell(row=r, column=k).fill = FILL_SEC
        msec[sec] = r
        r += 2
    for lab, frm in [("GROSS PROFIT", lambda L: f"={L}{msec['Revenue']}-{L}{msec['Direct Costs']}"),
                     ("OPERATING PROFIT", lambda L: f"={L}{msec['Revenue']}-{L}{msec['Direct Costs']}-{L}{msec['Operating Expenses']}")]:
        mp.cell(row=r, column=1, value=lab).font = F_BOLD
        for k in range(2, 15):
            L = get_column_letter(k)
            mp.cell(row=r, column=k, value=frm(L)).font = F_BOLD
            mp.cell(row=r, column=k).fill = PatternFill("solid", fgColor="CCFBF1")
        msec[lab] = r
        r += 1
    mp.cell(row=r, column=1, value="Gross margin").font = F_B
    mp.cell(row=r + 1, column=1, value="Operating margin").font = F_B
    for k in range(2, 15):
        L = get_column_letter(k)
        mp.cell(row=r, column=k, value=f"=IFERROR({L}{msec['GROSS PROFIT']}/{L}{msec['Revenue']},0)").number_format = PCT
        mp.cell(row=r + 1, column=k, value=f"=IFERROR({L}{msec['OPERATING PROFIT']}/{L}{msec['Revenue']},0)").number_format = PCT
    for rr in range(8, r + 2):
        for k in range(1, 15):
            mp.cell(row=rr, column=k).border = BOX
            if k > 1 and mp.cell(row=rr, column=k).number_format != PCT:
                mp.cell(row=rr, column=k).number_format = USD
    mp.conditional_formatting.add(f"B{msec['OPERATING PROFIT']}:M{msec['OPERATING PROFIT']}", CellIsRule(operator="lessThan", formula=["0"], font=Font(name=FONT, bold=True, color="B91C1C")))
    mp.conditional_formatting.add(f"B{r + 1}:M{r + 1}", ColorScaleRule(start_type="min", start_color="FDE2E2", end_type="max", end_color="DCFCE7"))
    mp.freeze_panes = "B8"

    # ---- Budget vs actual
    bv = wb.create_sheet("Budget vs Actual", 5)
    title(bv, "Budget vs actual", "FY2025 and FY2026 budgets (prior-year actual x growth assumptions + planned items).")
    bv["A4"], bv["A5"], bv["A6"] = "Entity", "Fiscal year", "Variance alert threshold"
    input_cell(bv, "B4", "All entities"); input_cell(bv, "B5", 2026); input_cell(bv, "B6", 0.05, PCT, "Highlight variances larger than this % of budget")
    add_validation(bv, "B4", "=Lists!$A$4:$A$6", "Entity")
    add_validation(bv, "B5", "=Lists!$G$5:$G$6", "Fiscal year (budget years)")
    bv["C4"] = "=INDEX(Lists!$B$4:$B$6,MATCH(B4,Lists!$A$4:$A$6,0))"
    header(bv, 8, 1, ["Month", "Revenue actual", "Revenue budget", "Var", "Var %", "Op profit actual", "Op profit budget", "Var", "Var %", "Opex actual", "Opex budget", "Var %"],
           [12, 14, 14, 12, 9, 14, 14, 12, 9, 13, 13, 9])
    for k in range(1, 13):
        r = 8 + k
        bv.cell(row=r, column=1, value=f"=DATE($B$5,{k},1)").number_format = "mmm yy"
        def A(sec):
            return f'SUMIFS({M("E")},{M("A")},$C$4,{M("B")},$A{r},{M("D")},"{sec}")'
        def Bd(sec):
            return f'SUMIFS({BU("E")},{BU("A")},$C$4,{BU("B")},$A{r},{BU("D")},"{sec}")'
        bv.cell(row=r, column=2, value=f"={A('Revenue')}")
        bv.cell(row=r, column=3, value=f"={Bd('Revenue')}")
        bv.cell(row=r, column=4, value=f"=IF(C{r}=0,0,B{r}-C{r})")
        bv.cell(row=r, column=5, value=f"=IFERROR(D{r}/C{r},0)")
        bv.cell(row=r, column=6, value=f"={A('Revenue')}+{A('Direct Costs')}+{A('Operating Expenses')}")
        bv.cell(row=r, column=7, value=f"={Bd('Revenue')}+{Bd('Direct Costs')}+{Bd('Operating Expenses')}")
        bv.cell(row=r, column=8, value=f"=IF(C{r}=0,0,F{r}-G{r})")
        bv.cell(row=r, column=9, value=f"=IFERROR(H{r}/ABS(G{r}),0)")
        bv.cell(row=r, column=10, value=f"=-{A('Operating Expenses')}")
        bv.cell(row=r, column=11, value=f"=-{Bd('Operating Expenses')}")
        bv.cell(row=r, column=12, value=f"=IFERROR(J{r}/K{r}-1,0)")
    r = 21
    bv.cell(row=r, column=1, value="YTD").font = F_BOLD
    for c in (2, 3, 4, 6, 7, 8, 10, 11):
        L = get_column_letter(c)
        bv.cell(row=r, column=c, value=f"=SUM({L}9:{L}20)")
    bv.cell(row=r, column=5, value="=IFERROR(D21/C21,0)"); bv.cell(row=r, column=9, value="=IFERROR(H21/ABS(G21),0)"); bv.cell(row=r, column=12, value="=IFERROR(J21/K21-1,0)")
    for rr in range(9, 22):
        for c in range(1, 13):
            cell = bv.cell(row=rr, column=c)
            cell.border = BOX
            cell.font = F_BOLD if rr == 21 else F_B
            if c > 1:
                cell.number_format = PCT if c in (5, 9, 12) else USD
            if rr == 21:
                cell.fill = FILL_SEC
    for col, good_up in (("E", True), ("I", True), ("L", False)):
        up, down = (GRN_F, RED_F) if good_up else (RED_F, GRN_F)
        bv.conditional_formatting.add(f"{col}9:{col}21", FormulaRule(formula=[f"{col}9>$B$6"], fill=up))
        bv.conditional_formatting.add(f"{col}9:{col}21", FormulaRule(formula=[f"{col}9<-$B$6"], fill=down))
    bch = BarChart()
    bch.type, bch.title, bch.height, bch.width = "col", "Revenue: actual vs budget", 7.5, 18
    bch.add_data(Reference(bv, min_col=2, max_col=3, min_row=8, max_row=20), titles_from_data=True)
    bch.set_categories(Reference(bv, min_col=1, min_row=9, max_row=20))
    bch.y_axis.number_format = '$#,##0'; bch.x_axis.number_format = "mmm"
    bch.roundedCorners = False; bch.legend.position = "b"; bch.legend.overlay = False
    bch.x_axis.delete = False; bch.y_axis.delete = False
    bv.add_chart(bch, "A24")

    # ---- Technician page: one technician, one page (copy-free: pick from the drop-down)
    techs = load("dim_technician")
    header(ls, 3, 9, ["Technician", "Tech id"], [24, 10])
    for i, t in enumerate(techs.itertuples(), start=4):
        ls.cell(row=i, column=9, value=f"{t.tech_name} ({t.tech_id})")
        ls.cell(row=i, column=10, value=t.tech_id)
    tl1, tl2 = 4, 3 + len(techs)
    tp = wb.create_sheet("Technician Page")
    title(tp, "Technician page - one technician at a glance", "Synthetic data. Pick a technician (yellow); the week follows the Weekly P&L tab. Gross profit = revenue - parts - technician pay.")
    for col, wd in zip("ABCDEFGHI", [26, 15, 15, 15, 15, 15, 15, 12, 13]):
        tp.column_dimensions[col].width = wd
    tp["A4"], tp["A5"] = "Technician", "Week start"
    tp["A4"].font = tp["A5"].font = F_BOLD
    input_cell(tp, "B4", f"{techs.iloc[0].tech_name} ({techs.iloc[0].tech_id})")
    tp.merge_cells("B4:C4")
    add_validation(tp, "B4", f"=Lists!$I${tl1}:$I${tl2}", "Technician")
    tp["B5"] = "='Weekly P&L'!F5"; tp["B5"].font = F_LINK; tp["B5"].number_format = DT
    tp["E4"] = "Tech id"; tp["F4"] = f"=INDEX(Lists!$J${tl1}:$J${tl2},MATCH(B4,Lists!$I${tl1}:$I${tl2},0))"
    header(tp, 7, 1, ["This week vs last", "This week", "Prior week", "Change", "13-wk average"])
    kpis = [("Jobs", "D", NUM), ("Revenue (customer paid)", "F", USD), ("Parts cost", "G", USD), ("Technician pay", "H", USD), ("Gross profit", "I", USD)]
    def tsum(col, off):
        return f'SUMIFS({TW(col)},{TW("A")},$F$4,{TW("C")},$B$5-{off})'
    for i, (lab, col, fmt) in enumerate(kpis):
        r = 8 + i
        tp.cell(row=r, column=1, value=lab).font = F_B
        tp.cell(row=r, column=2, value=f"={tsum(col, 0)}")
        tp.cell(row=r, column=3, value=f"={tsum(col, 7)}")
        tp.cell(row=r, column=4, value=f"=B{r}-C{r}")
        tp.cell(row=r, column=5, value=f'=SUMIFS({TW(col)},{TW("A")},$F$4,{TW("C")},">"&($B$5-91),{TW("C")},"<="&$B$5)/13')
        for c in range(1, 6):
            tp.cell(row=r, column=c).border = BOX
            if c > 1:
                tp.cell(row=r, column=c).number_format = fmt
    derived = [("Average ticket", "=IFERROR({c}9/{c}8,0)", USD), ("Gross profit per job", "=IFERROR({c}12/{c}8,0)", USD),
               ("Gross margin", "=IFERROR({c}12/{c}9,0)", PCT), ("Parts % of revenue", "=IFERROR({c}10/{c}9,0)", PCT)]
    for i, (lab, f, fmt) in enumerate(derived):
        r = 13 + i
        tp.cell(row=r, column=1, value=lab).font = F_BOLD
        for c, L in ((2, "B"), (3, "C"), (5, "E")):
            tp.cell(row=r, column=c, value=f.format(c=L)).number_format = fmt
        tp.cell(row=r, column=4, value=f"=B{r}-C{r}").number_format = fmt
        for c in range(1, 6):
            tp.cell(row=r, column=c).border = BOX
    tp.conditional_formatting.add("D9:D9", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F))
    tp.conditional_formatting.add("D12:D16", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F))
    tp.conditional_formatting.add("D12:D16", CellIsRule(operator="greaterThan", formula=["0"], fill=GRN_F))
    tp.conditional_formatting.add("D10:D11", CellIsRule(operator="greaterThan", formula=["0"], fill=AMB_F))
    header(tp, 19, 1, ["Week start", "Jobs", "Revenue", "Parts", "Technician pay", "Gross profit", "Avg ticket", "Margin", "GP / job"])
    for i in range(13):
        r = 20 + i
        tp.cell(row=r, column=1, value=f"=$B$5-{7 * (12 - i)}").number_format = DT
        for c, col in zip(range(2, 7), "DFGHI"):
            tp.cell(row=r, column=c, value=f'=SUMIFS({TW(col)},{TW("A")},$F$4,{TW("C")},$A{r})')
        tp.cell(row=r, column=7, value=f"=IFERROR(C{r}/B{r},0)")
        tp.cell(row=r, column=8, value=f"=IFERROR(F{r}/C{r},0)")
        tp.cell(row=r, column=9, value=f"=IFERROR(F{r}/B{r},0)")
        for c in range(1, 10):
            cell = tp.cell(row=r, column=c)
            cell.border, cell.font = BOX, F_B
            if c > 1:
                cell.number_format = NUM if c == 2 else (PCT if c == 8 else USD)
    tp.conditional_formatting.add("F20:F32", DataBarRule(start_type="min", end_type="max", color="0F766E"))
    tch = LineChart()
    tch.title, tch.height, tch.width = "Revenue and gross profit, last 13 weeks", 7.5, 17
    tch.add_data(Reference(tp, min_col=3, max_col=3, min_row=19, max_row=32), titles_from_data=True)
    tch.add_data(Reference(tp, min_col=6, max_col=6, min_row=19, max_row=32), titles_from_data=True)
    tch.set_categories(Reference(tp, min_col=1, min_row=20, max_row=32))
    tch.y_axis.number_format = '$#,##0'; tch.x_axis.number_format = "dd mmm"
    tch.roundedCorners = False; tch.legend.position = "b"; tch.legend.overlay = False
    tch.x_axis.delete = False; tch.y_axis.delete = False
    for srs in tch.series:
        srs.smooth = False
    tp.add_chart(tch, "K7")
    tp.freeze_panes = "A7"

    # ---- Weekly cash flow (direct method, cash basis)
    cash = load("fact_cash", parse_dates=["cash_date"])
    cash["week_start"] = cash.cash_date - pd.to_timedelta(cash.cash_date.dt.weekday, unit="D")
    cw_ = cash.groupby(["entity_id", "week_start", "cash_category"], as_index=False).amount.sum()
    cw_["amount"] = cw_.amount.round(2)
    c1, c2 = data_tab("Data_CashWeekly", cw_, "tblCashWeekly", {"week_start": DT, "amount": USD2})
    CW = lambda c: f"Data_CashWeekly!${c}${c1}:${c}${c2}"
    ob = pd.read_csv(ROOT / "data" / "raw" / "shared" / "opening_balances.csv")
    header(ls, 3, 12, ["Entity code", "Opening cash 1 Jan 2024"], [12, 22])
    for i, o in enumerate(ob.itertuples(), start=4):
        ls.cell(row=i, column=12, value=o.entity_id)
        ls.cell(row=i, column=13, value=float(o.opening_cash)).number_format = USD
    ob1, ob2 = 4, 3 + len(ob)
    cats = [c for c in ["Customer receipts", "Customer refunds", "Processing fees", "Technician payouts", "Parts suppliers",
                        "Creator payouts", "Inventory purchases", "Fulfillment (3PL)", "Software subscriptions", "Operating expenses",
                        "Sales tax remitted", "Owner distributions & contributions"] if c in set(cw_.cash_category)]
    cf = wb.create_sheet("Weekly Cash Flow")
    title(cf, "Weekly cash flow - last 13 weeks", "Cash basis (money actually in and out of the bank). Entity and week follow the Weekly P&L tab.")
    cf["A4"] = "Entity"; cf["B4"] = "='Weekly P&L'!B4"; cf["B4"].font = F_LINK
    cf["A5"] = "Week ending"; cf["B5"] = "='Weekly P&L'!F5"; cf["B5"].font = F_LINK; cf["B5"].number_format = DT
    cf["C4"] = "='Weekly P&L'!F4"; cf["C4"].font = F_LINK
    cols = ["Week start", "Opening cash"] + cats + ["Net cash flow", "Closing cash"]
    header(cf, 7, 1, cols, [12, 14] + [13] * len(cats) + [14, 14])
    ncat = len(cats)
    for i in range(13):
        r = 8 + i
        cf.cell(row=r, column=1, value=f"=$B$5-{7 * (12 - i)}").number_format = DT
        cf.cell(row=r, column=2, value=f'=SUMIFS(Lists!$M${ob1}:$M${ob2},Lists!$L${ob1}:$L${ob2},$C$4)+SUMIFS({CW("D")},{CW("A")},$C$4,{CW("B")},"<"&$A{r})')
        for j, cat in enumerate(cats):
            cf.cell(row=r, column=3 + j, value=f'=SUMIFS({CW("D")},{CW("A")},$C$4,{CW("B")},$A{r},{CW("C")},"{cat}")')
        L1, L2 = get_column_letter(3), get_column_letter(2 + ncat)
        cf.cell(row=r, column=3 + ncat, value=f"=SUM({L1}{r}:{L2}{r})")
        cf.cell(row=r, column=4 + ncat, value=f"=B{r}+{get_column_letter(3 + ncat)}{r}")
        for c in range(1, 5 + ncat):
            cell = cf.cell(row=r, column=c)
            cell.border, cell.font = BOX, F_B
            if c > 1:
                cell.number_format = USD
    tr_ = 21
    cf.cell(row=tr_, column=1, value="13-week total").font = F_BOLD
    for c in range(3, 4 + ncat):
        L = get_column_letter(c)
        cf.cell(row=tr_, column=c, value=f"=SUM({L}8:{L}20)").number_format = USD
    for c in range(1, 5 + ncat):
        cf.cell(row=tr_, column=c).fill = FILL_SEC
        cf.cell(row=tr_, column=c).font = F_BOLD
        cf.cell(row=tr_, column=c).border = BOX
    NL, CL = get_column_letter(3 + ncat), get_column_letter(4 + ncat)
    cf.conditional_formatting.add(f"{NL}8:{NL}20", CellIsRule(operator="lessThan", formula=["0"], fill=RED_F))
    cf.conditional_formatting.add(f"{NL}8:{NL}20", CellIsRule(operator="greaterThan", formula=["0"], fill=GRN_F))
    cf.conditional_formatting.add(f"{CL}8:{CL}20", DataBarRule(start_type="min", end_type="max", color="1F2A44"))
    cch = BarChart()
    cch.type, cch.title, cch.height, cch.width = "col", "Net cash flow by week", 7.5, 18
    cch.add_data(Reference(cf, min_col=3 + ncat, max_col=3 + ncat, min_row=7, max_row=20), titles_from_data=True)
    cch.set_categories(Reference(cf, min_col=1, min_row=8, max_row=20))
    cch.y_axis.number_format = '$#,##0'; cch.x_axis.number_format = "dd mmm"
    cch.roundedCorners = False; cch.legend.position = "b"; cch.legend.overlay = False
    cch.x_axis.delete = False; cch.y_axis.delete = False
    cch.x_axis.tickLblPos = "low"
    cf.add_chart(cch, "A27")
    cf.freeze_panes = "B8"

    for name, pos in (("Technician Page", 4), ("Weekly Cash Flow", 5)):
        wb.move_sheet(name, offset=pos - wb.sheetnames.index(name))
    wb.move_sheet("Lists", offset=len(wb.sheetnames))
    wb.active = 1
    p = OUT / "Weekly_PnL_Report.xlsx"
    wb.save(p)
    return p


# ============================================================================= 3. RECONCILIATION
def build_reconciliation():
    inv = load("recon_ar_invoice_status", parse_dates=["invoice_date", "write_off_date"])
    pay = load("recon_ar_payment_matches", parse_dates=["txn_date", "deposit_date"])
    period_start, period_end = pd.Timestamp("2026-09-01"), AS_OF
    sel = inv[((inv.invoice_date >= period_start) | (inv.ar_balance > 0.005)) & (inv.invoice_status == "Issued") & (inv.invoice_total > 0)].copy()
    sel_ids = set(sel.invoice_number)
    # write-offs posted in the period on invoices not otherwise listed are included so the roll-forward is complete
    wo_nov = inv[(inv.write_off_date >= "2026-11-01") & (inv.write_off_date <= AS_OF)]
    sel = pd.concat([sel, wo_nov[~wo_nov.invoice_number.isin(sel_ids)]]).drop_duplicates("invoice_number").sort_values(["invoice_date", "invoice_number"])
    sel_ids = set(sel.invoice_number)
    p = pay[((pay.txn_date >= period_start) & (pay.txn_date <= period_end)) | pay.matched_invoice.isin(sel_ids)].copy()
    p = p.sort_values(["txn_date", "payment_id"])
    bal = load("balances_monthly", parse_dates=["month_end"])
    opening_ar = float(bal[(bal.entity_id == "AR") & (bal.month_end == "2026-10-31")].accounts_receivable.iloc[0])

    wb = Workbook()
    readme(wb, "Payment Reconciliation - November 2026 close", [
        "What this workbook does:",
        "Month-end receivables close for Northpoint Appliance Repair plus the payables-side audits for both businesses.",
        "Customer payments from Square, Zelle, Venmo, cash and checks are standardized into one Payments tab. The Python matching engine (python/reconciliation.py) assigns each payment to an invoice using five ranked rules; Excel formulas then compute applied amounts, open balances, status, aging and the AR roll-forward, and independently re-match payments with an Excel-only rule to show where the engine adds value.",
        "",
        "Tabs:",
        "Summary - AR roll-forward (opening + invoiced - collected - written off = closing = aging total), payment-source breakdown, match-rule breakdown, exception counts.",
        "Invoices - Sep-Nov 2026 invoices plus every older invoice still open. Applied, balance, status and aging are formulas.",
        "Payments - all payments in Sep-Nov 2026 and older payments on listed invoices. Duplicate-check and Excel re-match are formulas.",
        "Supplier AP - supplier invoices vs parts used on jobs, payments, duplicate-payment and variance checks (formulas).",
        "Tech Payouts - commission recalculated from jobs vs amount paid (formulas).",
        "Creator Audit - creator invoices vs contract rate and content log (COUNTIFS on the Content tab).",
        "Subscriptions - renewals, unused seats, charges after cancellation and duplicate charges (formulas).",
        "Exceptions - the full exception log for both businesses.",
        "",
        "Rules used:",
        "Match rules: 1 exact invoice reference (voided invoices redirect to their replacement) -> 2 customer name + exact open amount -> 3 customer name, single open invoice or 85-99% short-pay -> 4 repeat payment on an already-paid invoice (overpayment) -> 5 surname + amount within 30 days (spouse / family payer) -> otherwise unmatched.",
        "Residential invoices still open 120 days after invoicing are written off at that month end. Property-manager accounts are escalated, not written off.",
        "Cash-basis receipts vs accrual revenue: invoices are revenue on the invoice date; payments only clear receivables.",
    ])
    # Payments tab
    pw = wb.create_sheet("Payments")
    pcols = ["payment_id", "source", "source_txn_id", "txn_date", "txn_type", "payer_name", "gross_amount", "fee", "net_amount", "memo",
             "invoice_ref", "match_rule", "matched_invoice", "applied_amount", "unapplied_amount", "match_status"]
    pp = p[pcols].copy()
    a1, a2 = write_table(pw, pp, "tblPayments", {"txn_date": DT, "gross_amount": USD2, "fee": USD2, "net_amount": USD2, "applied_amount": USD2, "unapplied_amount": USD2},
                         widths={"memo": 24, "match_rule": 34, "payer_name": 22, "match_status": 28})
    extra = ["Duplicate txn id?", "Excel re-match", "Agrees with engine?"]
    for j, h in enumerate(extra):
        c = pw.cell(row=1, column=17 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        pw.column_dimensions[get_column_letter(17 + j)].width = 18
    # Invoices tab
    iw = wb.create_sheet("Invoices")
    icols = ["invoice_number", "invoice_date", "customer_name", "customer_type", "tech_id", "location_id", "invoice_total", "write_off_amount", "write_off_date"]
    ii = sel[icols].copy()
    b1, b2 = write_table(iw, ii, "tblInvoices", {"invoice_date": DT, "invoice_total": USD2, "write_off_amount": USD2, "write_off_date": DT}, widths={"customer_name": 26})
    icalc = ["Applied (formula)", "Overpaid", "Open balance", "AR balance", "Days outstanding", "Aging bucket", "Status", "Match key"]
    for j, h in enumerate(icalc):
        c = iw.cell(row=1, column=10 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        iw.column_dimensions[get_column_letter(10 + j)].width = 15
    iw.column_dimensions["Q"].width = 34
    PR = lambda c: f"Payments!${c}${a1}:${c}${a2}"
    IR = lambda c: f"Invoices!${c}${b1}:${c}${b2}"
    for r in range(b1, b2 + 1):
        iw.cell(row=r, column=10, value=f'=SUMIFS({PR("N")},{PR("M")},$A{r},{PR("P")},"Matched*")').number_format = USD2
        iw.cell(row=r, column=11, value=f'=SUMIFS({PR("O")},{PR("M")},$A{r},{PR("P")},"Matched - overpayment")').number_format = USD2
        iw.cell(row=r, column=12, value=f"=ROUND(G{r}-J{r},2)").number_format = USD2
        iw.cell(row=r, column=13, value=f"=ROUND(L{r}-H{r},2)").number_format = USD2
        iw.cell(row=r, column=14, value=f"=Summary!$C$4-B{r}").number_format = NUM
        iw.cell(row=r, column=15, value=f'=IF(M{r}<=0.005,"",IF(N{r}<=30,"0-30",IF(N{r}<=60,"31-60",IF(N{r}<=90,"61-90","90+"))))')
        iw.cell(row=r, column=16, value=f'=IF(H{r}>0,"Written off",IF(K{r}>0.005,"Overpaid",IF(L{r}<=0.005,"Paid",IF(J{r}>0,"Partially paid","Unpaid"))))')
        iw.cell(row=r, column=17, value=f'=UPPER(C{r})&"|"&TEXT(L{r}+J{r},"0.00")')
    iw.conditional_formatting.add(f"P{b1}:P{b2}", CellIsRule(operator="equal", formula=['"Unpaid"'], fill=RED_F))
    iw.conditional_formatting.add(f"P{b1}:P{b2}", CellIsRule(operator="equal", formula=['"Partially paid"'], fill=AMB_F))
    iw.conditional_formatting.add(f"P{b1}:P{b2}", CellIsRule(operator="equal", formula=['"Overpaid"'], fill=PatternFill("solid", fgColor="E9D5FF")))
    iw.conditional_formatting.add(f"O{b1}:O{b2}", CellIsRule(operator="equal", formula=['"90+"'], font=Font(name=FONT, bold=True, color="B91C1C")))
    for r in range(a1, a2 + 1):
        pw.cell(row=r, column=17, value=f'=IF(COUNTIF($C${a1}:$C${a2},C{r})>1,"DUPLICATE","")')
        pw.cell(row=r, column=18, value=f'=IF(E{r}<>"Payment","",IF(AND(K{r}<>"",COUNTIF({IR("A")},K{r})>0),K{r},IFERROR(INDEX({IR("A")},MATCH(UPPER(F{r})&"|"&TEXT(G{r},"0.00"),{IR("Q")},0)),"")))')
        pw.cell(row=r, column=19, value=f'=IF(OR(E{r}<>"Payment",LEFT(P{r},9)="Duplicate"),"",IF(R{r}=M{r},"Yes",IF(R{r}="","Engine only","Differs")))')
    pw.conditional_formatting.add(f"Q{a1}:Q{a2}", CellIsRule(operator="equal", formula=['"DUPLICATE"'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))
    pw.conditional_formatting.add(f"P{a1}:P{a2}", CellIsRule(operator="equal", formula=['"Unmatched"'], fill=RED_F))
    pw.conditional_formatting.add(f"P{a1}:P{a2}", CellIsRule(operator="equal", formula=['"Matched - overpayment"'], fill=AMB_F))

    # Summary
    sw = wb.create_sheet("Summary", 1)
    title(sw, "November 2026 receivables close - Northpoint Appliance Repair", "Synthetic data. All figures are formulas over the Invoices and Payments tabs unless marked as input.")
    for col, wd in zip("ABCDEFG", [44, 16, 16, 16, 16, 16, 16]):
        sw.column_dimensions[col].width = wd
    sw["B3"], sw["C3"] = "Period start", "Period end (as-of)"
    input_cell(sw, "B4", date(2026, 11, 1), DT); input_cell(sw, "C4", date(2026, 11, 30), DT)
    sw["A4"] = "Close period"; sw["A4"].font = F_BOLD
    sw["A6"] = "AR roll-forward"; sw["A6"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    rows = [("Opening AR at 31 Oct 2026 (from balances_monthly)", None),
            ("+ Invoices issued in period", f'=SUMIFS({IR("G")},{IR("B")},">="&$B$4,{IR("B")},"<="&$C$4)'),
            ("- Payments applied in period", f'=-SUMIFS({PR("N")},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4,{PR("P")},"Matched*")'),
            ("- Write-offs in period (120-day rule)", f'=-SUMIFS({IR("H")},{IR("I")},">="&$B$4,{IR("I")},"<="&$C$4)'),
            ("Expected closing AR", "=SUM(B7:B10)"),
            ("Closing AR per invoice aging (Invoices tab)", f'=SUM({IR("M")})'),
            ("Difference", "=ROUND(B11-B12,2)"),
            ("Status", '=IF(ABS(B13)<1,"RECONCILED","INVESTIGATE")')]
    for i, (lab, f) in enumerate(rows):
        r = 7 + i
        sw.cell(row=r, column=1, value=lab).font = F_BOLD if lab.startswith(("Expected", "Closing", "Status")) else F_B
        if f is None:
            input_cell(sw, f"B{r}", round(opening_ar, 2), USD2, "Opening balance from data/processed/balances_monthly.csv (prior close)")
        else:
            sw.cell(row=r, column=2, value=f).number_format = USD2
        sw.cell(row=r, column=2).border = BOX
    sw.conditional_formatting.add("B14", CellIsRule(operator="equal", formula=['"RECONCILED"'], fill=GRN_F, font=Font(name=FONT, bold=True, color="15803D")))
    sw.conditional_formatting.add("B14", CellIsRule(operator="equal", formula=['"INVESTIGATE"'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))

    sw["A16"] = "Aging of closing AR"; sw["A16"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(sw, 17, 1, ["Bucket", "Invoices", "Balance", "% of AR"])
    for i, bkt in enumerate(["0-30", "31-60", "61-90", "90+"]):
        r = 18 + i
        sw.cell(row=r, column=1, value=bkt)
        sw.cell(row=r, column=2, value=f'=COUNTIFS({IR("O")},A{r})').number_format = NUM
        sw.cell(row=r, column=3, value=f'=SUMIFS({IR("M")},{IR("O")},A{r})').number_format = USD2
        sw.cell(row=r, column=4, value=f"=IFERROR(C{r}/$B$12,0)").number_format = PCT
    sw.conditional_formatting.add("C18:C21", DataBarRule(start_type="num", start_value=0, end_type="max", color="F59E0B"))

    sw["A23"] = "Receipts in period by source"; sw["A23"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(sw, 24, 1, ["Source", "Transactions", "Gross", "Fees", "Net", "Excluded duplicates"])
    for i, src in enumerate(["Square", "Zelle", "Venmo", "Cash", "Check"]):
        r = 25 + i
        crit = f'{PR("B")},A{r},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4,{PR("E")},"Payment"'
        sw.cell(row=r, column=1, value=src)
        sw.cell(row=r, column=2, value=f'=COUNTIFS({crit},{PR("P")},"<>Duplicate export row - excluded")').number_format = NUM
        sw.cell(row=r, column=3, value=f'=SUMIFS({PR("G")},{crit},{PR("P")},"<>Duplicate export row - excluded")').number_format = USD2
        sw.cell(row=r, column=4, value=f'=SUMIFS({PR("H")},{crit},{PR("P")},"<>Duplicate export row - excluded")').number_format = USD2
        sw.cell(row=r, column=5, value=f"=C{r}-D{r}").number_format = USD2
        sw.cell(row=r, column=6, value=f'=COUNTIFS({crit},{PR("P")},"Duplicate export row - excluded")').number_format = NUM
    sw.cell(row=30, column=1, value="Total").font = F_BOLD
    for c in range(2, 7):
        L = get_column_letter(c)
        sw.cell(row=30, column=c, value=f"=SUM({L}25:{L}29)").number_format = USD2 if c in (3, 4, 5) else NUM
    sw["A31"] = "Proof: gross receipts = applied + unapplied (overpayments, unmatched)"
    sw["B31"] = f'=ROUND(C30-(SUMIFS({PR("N")},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4,{PR("E")},"Payment")+SUMIFS({PR("O")},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4,{PR("E")},"Payment",{PR("P")},"<>Duplicate export row - excluded")),2)'
    sw["B31"].number_format = USD2
    sw["C31"] = '=IF(ABS(B31)<0.01,"TIES","CHECK")'
    sw.conditional_formatting.add("C31", CellIsRule(operator="equal", formula=['"TIES"'], fill=GRN_F))

    sw["A33"] = "Matching results (period payments)"; sw["A33"].font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(sw, 34, 1, ["Match status / rule", "Payments", "Amount"])
    stats = ["Matched", "Matched - overpayment", "Unmatched", "Duplicate export row - excluded", "Refund"]
    for i, st_ in enumerate(stats):
        r = 35 + i
        sw.cell(row=r, column=1, value=st_)
        sw.cell(row=r, column=2, value=f'=COUNTIFS({PR("P")},A{r},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4)').number_format = NUM
        sw.cell(row=r, column=3, value=f'=SUMIFS({PR("G")},{PR("P")},A{r},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4)').number_format = USD2
    rules = sorted(pay.match_rule.replace("", np.nan).dropna().unique())
    r0 = 35 + len(stats) + 1
    for i, ru in enumerate(rules):
        r = r0 + i
        sw.cell(row=r, column=1, value=ru)
        sw.cell(row=r, column=2, value=f'=COUNTIFS({PR("L")},A{r},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4)').number_format = NUM
        sw.cell(row=r, column=3, value=f'=SUMIFS({PR("G")},{PR("L")},A{r},{PR("D")},">="&$B$4,{PR("D")},"<="&$C$4)').number_format = USD2
    r = r0 + len(rules) + 1
    sw.cell(row=r, column=1, value="Excel re-match agrees with engine").font = F_BOLD
    sw.cell(row=r, column=2, value=f'=COUNTIF(Payments!$S${a1}:$S${a2},"Yes")').number_format = NUM
    sw.cell(row=r, column=3, value=f'=IFERROR(B{r}/(COUNTIF(Payments!$S${a1}:$S${a2},"Yes")+COUNTIF(Payments!$S${a1}:$S${a2},"Engine only")+COUNTIF(Payments!$S${a1}:$S${a2},"Differs")),0)').number_format = PCT
    sw.cell(row=r + 1, column=1, value="Matched only by engine rules 3-5 (partials, spouse payers, repeats)").font = F_B
    sw.cell(row=r + 1, column=2, value=f'=COUNTIF(Payments!$S${a1}:$S${a2},"Engine only")').number_format = NUM
    sw.cell(row=r + 2, column=1, value="Excel and engine disagree").font = F_B
    sw.cell(row=r + 2, column=2, value=f'=COUNTIF(Payments!$S${a1}:$S${a2},"Differs")').number_format = NUM
    sw.conditional_formatting.add(f"B{r + 2}", CellIsRule(operator="greaterThan", formula=["0"], fill=AMB_F))

    # ---- Supplier AP
    sa = wb.create_sheet("Supplier AP")
    si = load("recon_ar_supplier_invoices", parse_dates=["invoice_date", "due_date", "last_paid"])
    si = si[si.invoice_date >= "2025-07-01"][["supplier_invoice_no", "supplier_id", "location_id", "invoice_date", "due_date", "freight", "parts_used", "invoice_amount"]]
    sp = load("stg_ar_supplier_payments", parse_dates=["payment_date"])
    sp = sp[sp.supplier_invoice_no.isin(si.supplier_invoice_no)]
    s1, s2 = write_table(sa, si, "tblSupplierInv", {"invoice_date": DT, "due_date": DT, "freight": USD2, "parts_used": USD2, "invoice_amount": USD2})
    spw = wb.create_sheet("Supplier Payments")
    q1, q2 = write_table(spw, sp, "tblSupplierPay", {"payment_date": DT, "amount": USD2})
    SP = lambda c: f"'Supplier Payments'!${c}${q1}:${c}${q2}"
    for j, h in enumerate(["Expected (parts + freight)", "Variance", "Paid", "# payments", "Balance", "Status"]):
        c = sa.cell(row=1, column=9 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        sa.column_dimensions[get_column_letter(9 + j)].width = 16
    sa.column_dimensions["N"].width = 22
    for r in range(s1, s2 + 1):
        sa.cell(row=r, column=9, value=f"=G{r}+F{r}").number_format = USD2
        sa.cell(row=r, column=10, value=f"=ROUND(H{r}-I{r},2)").number_format = USD2
        sa.cell(row=r, column=11, value=f'=SUMIFS({SP("D")},{SP("C")},A{r})').number_format = USD2
        sa.cell(row=r, column=12, value=f'=COUNTIFS({SP("C")},A{r})')
        sa.cell(row=r, column=13, value=f"=ROUND(H{r}-K{r},2)").number_format = USD2
        sa.cell(row=r, column=14, value=f'=IF(L{r}>1,"DUPLICATE PAYMENT",IF(ABS(J{r})>1,"VARIANCE - DISPUTE",IF(M{r}<=0.005,"Paid",IF(E{r}<Summary!$C$4,"Past due","Open"))))')
    sa.conditional_formatting.add(f"N{s1}:N{s2}", CellIsRule(operator="equal", formula=['"DUPLICATE PAYMENT"'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))
    sa.conditional_formatting.add(f"N{s1}:N{s2}", CellIsRule(operator="equal", formula=['"VARIANCE - DISPUTE"'], fill=AMB_F))
    sa.conditional_formatting.add(f"N{s1}:N{s2}", CellIsRule(operator="equal", formula=['"Past due"'], fill=AMB_F))

    # ---- Tech payouts
    tp = wb.create_sheet("Tech Payouts")
    po = load("recon_ar_technician_payouts", parse_dates=["period_start", "period_end", "pay_date"])
    po = po[po.period_start >= "2025-07-01"][["payout_id", "tech_id", "period_start", "period_end", "pay_date", "status", "expected_commission", "amount_paid"]]
    o1, o2 = write_table(tp, po, "tblPayouts", {"period_start": DT, "period_end": DT, "pay_date": DT, "expected_commission": USD2, "amount_paid": USD2})
    for j, h in enumerate(["Variance", "Outstanding", "Check"]):
        c = tp.cell(row=1, column=9 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        tp.column_dimensions[get_column_letter(9 + j)].width = 16
    for r in range(o1, o2 + 1):
        tp.cell(row=r, column=9, value=f'=IF(F{r}="Paid",ROUND(H{r}-G{r},2),0)').number_format = USD2
        tp.cell(row=r, column=10, value=f'=IF(F{r}="Paid",0,G{r})').number_format = USD2
        tp.cell(row=r, column=11, value=f'=IF(ABS(I{r})>1,"RECOVER",IF(J{r}>0,"Accrue",""))')
    tp.conditional_formatting.add(f"K{o1}:K{o2}", CellIsRule(operator="equal", formula=['"RECOVER"'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))

    # ---- Creator audit
    cc = wb.create_sheet("Content")
    ct = load("stg_bb_content_log", parse_dates=["produced_date", "published_date"])
    ct["published_month"] = ct.published_date.dt.to_period("M").dt.to_timestamp()
    ct = ct[["video_id", "creator_id", "platform", "product_sku", "produced_date", "published_date", "published_month", "status", "views"]]
    k1, k2 = write_table(cc, ct, "tblContent", {"produced_date": DT, "published_date": DT, "published_month": DT, "views": NUM})
    crw = wb.create_sheet("Creators")
    crs = load("dim_creator")[["creator_id", "handle", "platform", "tier", "fee_per_video", "commission_pct", "videos_per_month", "contract_start", "contract_end", "discount_code"]]
    z1, z2 = write_table(crw, crs, "tblCreators", {"fee_per_video": USD2, "commission_pct": PCT})
    ca = wb.create_sheet("Creator Audit")
    ci = load("recon_bb_creator_invoices", parse_dates=["service_month", "invoice_date", "paid_date"])
    ci = ci[["creator_invoice_no", "creator_id", "handle", "service_month", "invoice_date", "videos_billed", "rate_billed", "commission_billed", "invoice_amount", "commission_expected", "amount_paid", "paid_date"]]
    e1, e2 = write_table(ca, ci, "tblCreatorInv", {"service_month": DT, "invoice_date": DT, "rate_billed": USD2, "commission_billed": USD2, "invoice_amount": USD2,
                                                   "commission_expected": USD2, "amount_paid": USD2, "paid_date": DT})
    CT = lambda c: f"Content!${c}${k1}:${c}${k2}"
    CR = lambda c: f"Creators!${c}${z1}:${c}${z2}"
    for j, h in enumerate(["Videos published (COUNTIFS)", "Contract rate", "Expected amount", "Duplicate?", "Approved", "Variance", "Audit result", "Overdue?"]):
        c = ca.cell(row=1, column=13 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        ca.column_dimensions[get_column_letter(13 + j)].width = 16
    ca.column_dimensions["S"].width = 40
    for r in range(e1, e2 + 1):
        ca.cell(row=r, column=13, value=f'=COUNTIFS({CT("B")},B{r},{CT("G")},D{r},{CT("H")},"Published")')
        ca.cell(row=r, column=14, value=f'=INDEX({CR("E")},MATCH(B{r},{CR("A")},0))').number_format = USD2
        ca.cell(row=r, column=15, value=f"=ROUND(M{r}*N{r}+J{r},2)").number_format = USD2
        ca.cell(row=r, column=16, value=f'=IF(COUNTIFS($B${e1}:B{r},B{r},$D${e1}:D{r},D{r})>1,"DUPLICATE","")')
        ca.cell(row=r, column=17, value=f'=IF(P{r}="DUPLICATE",0,O{r})').number_format = USD2
        ca.cell(row=r, column=18, value=f"=ROUND(I{r}-Q{r},2)").number_format = USD2
        ca.cell(row=r, column=19, value=f'=IF(P{r}="DUPLICATE","Duplicate invoice",IF(F{r}>M{r},"Billed "&F{r}&" videos, "&M{r}&" published",IF(ABS(G{r}-N{r})>0.01,"Rate above contract",IF(ABS(H{r}-J{r})>1,"Commission not net of refunds","OK"))))')
        ca.cell(row=r, column=20, value=f'=IF(AND(K{r}=0,Summary!$C$4-E{r}>15),"OVERDUE","")')
    ca.conditional_formatting.add(f"S{e1}:S{e2}", CellIsRule(operator="notEqual", formula=['"OK"'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))
    ca.conditional_formatting.add(f"T{e1}:T{e2}", CellIsRule(operator="equal", formula=['"OVERDUE"'], fill=AMB_F))

    # ---- Subscriptions
    sb = wb.create_sheet("Subscriptions")
    subs = load("recon_bb_subscriptions", parse_dates=["start_date", "cancel_date", "next_renewal_date"])
    subs = subs[["subscription_id", "vendor", "purpose", "billing_cycle", "start_date", "cancel_date", "next_renewal_date", "current_price", "seats_purchased", "seats_active", "owner_team"]]
    g1, g2 = write_table(sb, subs, "tblSubs", {"start_date": DT, "cancel_date": DT, "next_renewal_date": DT, "current_price": USD2})
    for j, h in enumerate(["Annualized cost", "Days to renewal", "Unused seats", "Unused seat cost / yr", "Action"]):
        c = sb.cell(row=1, column=12 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        sb.column_dimensions[get_column_letter(12 + j)].width = 17
    sb.column_dimensions["P"].width = 30
    for r in range(g1, g2 + 1):
        sb.cell(row=r, column=12, value=f'=IF(F{r}<>"",0,IF(D{r}="Annual",H{r},H{r}*12))').number_format = USD2
        sb.cell(row=r, column=13, value=f'=IF(G{r}="","",G{r}-Summary!$C$4)')
        sb.cell(row=r, column=14, value=f'=IF(F{r}<>"",0,I{r}-J{r})')
        sb.cell(row=r, column=15, value=f"=IFERROR(L{r}/I{r}*N{r},0)").number_format = USD2
        sb.cell(row=r, column=16, value=f'=IF(F{r}<>"","Cancelled - check for charges",IF(AND(D{r}="Annual",M{r}<=45),"Renewal decision due",IF(N{r}>0,"Remove unused seats","")))')
    sb.conditional_formatting.add(f"P{g1}:P{g2}", CellIsRule(operator="equal", formula=['"Renewal decision due"'], fill=AMB_F))
    sb.conditional_formatting.add(f"P{g1}:P{g2}", CellIsRule(operator="equal", formula=['"Remove unused seats"'], fill=AMB_F))
    sch = wb.create_sheet("Subscription Charges")
    ch = load("recon_bb_subscription_charges", parse_dates=["charge_date", "cancel_date"])
    ch["charge_month"] = ch.charge_date.dt.to_period("M").dt.to_timestamp()
    ch = ch[["charge_date", "charge_month", "subscription_id", "vendor", "description", "amount", "cancel_date"]]
    h1, h2 = write_table(sch, ch, "tblCharges", {"charge_date": DT, "charge_month": DT, "amount": USD2, "cancel_date": DT}, widths={"description": 30})
    for j, h in enumerate(["Charged after cancel?", "Duplicate in month?"]):
        c = sch.cell(row=1, column=8 + j, value=h)
        c.font, c.fill = F_H, PatternFill("solid", fgColor=TEAL)
        sch.column_dimensions[get_column_letter(8 + j)].width = 20
    for r in range(h1, h2 + 1):
        sch.cell(row=r, column=8, value=f'=IF(AND(G{r}<>"",A{r}>G{r}),"REFUND DUE","")')
        sch.cell(row=r, column=9, value=f'=IF(COUNTIFS($C${h1}:C{r},C{r},$B${h1}:B{r},B{r})>1,"DUPLICATE","")')
    sch.conditional_formatting.add(f"H{h1}:I{h2}", CellIsRule(operator="notEqual", formula=['""'], fill=RED_F, font=Font(name=FONT, bold=True, color="B91C1C")))

    # ---- Exceptions
    xw = wb.create_sheet("Exceptions")
    ex = load("exception_log", parse_dates=["txn_date"])
    x1, x2 = write_table(xw, ex, "tblExceptions", {"txn_date": DT, "amount": USD2}, widths={"detail": 70, "suggested_action": 34, "exception_type": 32})
    xw.conditional_formatting.add(f"E{x1}:E{x2}", CellIsRule(operator="equal", formula=['"High"'], fill=RED_F))
    # exception counts on summary
    X = lambda c: f"Exceptions!${c}${x1}:${c}${x2}"
    r = sw.max_row + 2
    sw.cell(row=r, column=1, value="Exception log (both businesses, all dates)").font = Font(name=FONT, size=12, bold=True, color=TEAL)
    header(sw, r + 1, 1, ["Exception type", "Appliance repair", "Beauty brand", "Amount"])
    for i, t in enumerate(sorted(ex.exception_type.unique())):
        rr = r + 2 + i
        sw.cell(row=rr, column=1, value=t)
        sw.cell(row=rr, column=2, value=f'=COUNTIFS({X("D")},A{rr},{X("B")},"AR")').number_format = NUM
        sw.cell(row=rr, column=3, value=f'=COUNTIFS({X("D")},A{rr},{X("B")},"BB")').number_format = NUM
        sw.cell(row=rr, column=4, value=f'=SUMIFS({X("H")},{X("D")},A{rr})').number_format = USD2

    wb.active = 1
    p = OUT / "Payment_Reconciliation.xlsx"
    wb.save(p)
    return p


def main():
    OUT.mkdir(exist_ok=True)
    print("Building Excel workbooks")
    results = {}
    for fn in (build_kpi_dashboard, build_weekly_pnl, build_reconciliation):
        p = fn()
        print(f"  saved {p.relative_to(ROOT)}")
        results[p.name] = recalc(p)
    bad = [k for k, v in results.items() if v and v.get("status") != "success"]
    if bad:
        sys.exit(f"formula errors in {bad}")


if __name__ == "__main__":
    main()
