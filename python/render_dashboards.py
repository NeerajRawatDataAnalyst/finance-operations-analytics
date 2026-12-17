"""
Step 8: render dashboard images to dashboards/.

These PNGs are generated with matplotlib from the same processed tables and KPI
definitions that the Excel workbooks, SQL views and Power BI measures use. They are
previews of the dashboard designs in power-bi/report-spec.md, NOT screenshots of a
Power BI report (no .pbix is included in this repository). excel-kpi-dashboard.png is
an actual render of excel/Finance_KPI_Dashboard.xlsx produced by LibreOffice.

ALL DATA IS SYNTHETIC.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "dashboards"

# reference palette (validated default slots, light mode) + status + inks
S1, S2, S3, S4 = "#257de0", "#f47230", "#00b894", "#f2a600"
CRIT, GOOD, WARN = "#dc3c3d", "#0aac23", "#fbb315"
INK, INK2, GRID, TILE = "#191919", "#666666", "#e6e6e6", "#f5f6f8"
ENT = {"AR": ("Appliance repair", S1), "BB": ("Beauty brand", S2)}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
                     "axes.edgecolor": GRID, "xtick.color": INK2, "ytick.color": INK2, "axes.titleweight": "bold",
                     "axes.titlesize": 11, "axes.titlelocation": "left", "axes.titlecolor": INK, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "text.parse_math": False, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True})
USD = mt.FuncFormatter(lambda v, _: (f"-${abs(v) / 1e3:,.0f}k" if v < 0 else f"${v / 1e3:,.0f}k") if abs(v) < 1e6 else f"${v / 1e6:,.1f}M")
PCTF = mt.FuncFormatter(lambda v, _: f"{v:.0%}")


def load(n, **kw):
    return pd.read_csv(PROC / f"{n}.csv", low_memory=False, **kw)


def money(v):
    s = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e6:
        return f"{s}${v / 1e6:,.2f}M"
    return f"{s}${v / 1e3:,.0f}k" if v >= 1e4 else (f"{s}${v / 1e3:,.1f}k" if v >= 1e3 else f"{s}${v:,.0f}")


def frame(title, subtitle, h=10.5):
    fig = plt.figure(figsize=(16, h), dpi=110, facecolor="white")
    fig.text(0.03, 0.965, title, fontsize=19, fontweight="bold", color=INK, va="top")
    fig.text(0.03, 0.928, subtitle, fontsize=10.5, color=INK2, va="top")
    fig.text(0.97, 0.965, "SYNTHETIC DATA - portfolio case study", fontsize=9, color=INK2, ha="right", va="top")
    return fig


def tiles(fig, items, y=0.80, h=0.095):
    n = len(items)
    w = 0.94 / n
    for i, (label, value, note) in enumerate(items):
        ax = fig.add_axes([0.03 + i * w + 0.004, y, w - 0.008, h])
        ax.set_facecolor(TILE)
        ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.text(0.06, 0.78, label, fontsize=9.5, color=INK2, transform=ax.transAxes, va="center")
        ax.text(0.06, 0.42, value, fontsize=20, fontweight="bold", color=INK, transform=ax.transAxes, va="center")
        if note:
            ax.text(0.06, 0.12, note, fontsize=8.5, color=INK2, transform=ax.transAxes, va="center")


def end_label(ax, x, y, text, color):
    ax.annotate(text, (x, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=INK,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    ax.plot([x], [y], "o", ms=5, color=color, mec="white", mew=1.5)


def dates(ax):
    loc = matplotlib.dates.AutoDateLocator(minticks=4, maxticks=8)
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(matplotlib.dates.ConciseDateFormatter(loc))


def footer(fig, text):
    fig.text(0.03, 0.015, text, fontsize=8.5, color=INK2)


# ============================================================================ 1 executive overview
def executive():
    k = load("kpi_monthly", parse_dates=["month"])
    ytd = k[k.month.dt.year == 2026]
    py = k[(k.month >= "2025-01-01") & (k.month <= "2025-11-01")]
    last = k[k.month == k.month.max()]
    rev, op = ytd.revenue.sum(), ytd.operating_profit.sum()
    fig = frame("Executive Finance Overview", "Both businesses combined, FY2026 year to date (Jan-Nov) unless noted. Accrual P&L; cash from the direct-method cash ledger.")
    tiles(fig, [("Revenue YTD", money(rev), f"{rev / py.revenue.sum() - 1:+.1%} vs same period 2025"),
                ("Gross profit YTD", money(ytd.gross_profit.sum()), f"{ytd.gross_profit.sum() / rev:.1%} gross margin"),
                ("Operating profit YTD", money(op), f"{op / rev:.1%} operating margin"),
                ("Revenue vs budget YTD", f"{rev / ytd.budget_revenue.sum() - 1:+.1%}", f"budget {money(ytd.budget_revenue.sum())}"),
                ("Cash, 30 Nov 2026", money(last.cash.sum()), "after owner distributions"),
                ("Receivables, 30 Nov", money((last.accounts_receivable + last.platform_receivable).sum()), "unpaid invoices + payouts in transit")])
    gs = fig.add_gridspec(2, 2, left=0.06, right=0.95, top=0.72, bottom=0.07, hspace=0.42, wspace=0.18)
    ax = fig.add_subplot(gs[0, 0])
    for e, (lab, c) in ENT.items():
        d = k[k.entity_id == e]
        ax.plot(d.month, d.revenue, color=c, lw=2)
        end_label(ax, d.month.iloc[-1], d.revenue.iloc[-1], lab, c)
    ax.set_title("Monthly revenue by business"); dates(ax)
    ax.yaxis.set_major_formatter(USD); ax.set_xlim(right=k.month.max() + pd.Timedelta(days=120))
    ax = fig.add_subplot(gs[0, 1])
    c = k.groupby("month")[["operating_profit", "revenue"]].sum().reset_index()
    cols = [S1 if v >= 0 else CRIT for v in c.operating_profit]
    ax.bar(c.month, c.operating_profit, width=22, color=cols)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_title("Operating profit by month (combined)"); dates(ax)
    ax.yaxis.set_major_formatter(USD)
    neg = c[c.operating_profit < 0]
    if len(neg):
        ax.text(0.02, 0.93, f"Loss months: {', '.join(neg.month.dt.strftime('%b %Y'))} (labelled red)", transform=ax.transAxes, fontsize=8.5, color=INK2)
    ax = fig.add_subplot(gs[1, 0])
    for e, (lab, cc) in ENT.items():
        d = k[k.entity_id == e]
        ax.plot(d.month, d.cash, color=cc, lw=2)
        end_label(ax, d.month.iloc[-1], d.cash.iloc[-1], lab, cc)
    ax.set_title("Month-end cash balance"); dates(ax)
    ax.yaxis.set_major_formatter(USD); ax.set_xlim(right=k.month.max() + pd.Timedelta(days=120))
    ax = fig.add_subplot(gs[1, 1])
    b = k[k.month.dt.year == 2026].groupby("month")[["revenue", "budget_revenue"]].sum().reset_index()
    var = b.revenue / b.budget_revenue - 1
    ax.bar(b.month, var, width=22, color=[S1 if v >= 0 else CRIT for v in var])
    ax.axhline(0, color=INK2, lw=0.8)
    for x, v in zip(b.month, var):
        ax.text(x, v + (0.006 if v >= 0 else -0.006), f"{v:+.0%}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8, color=INK)
    ax.set_title("FY2026 revenue vs budget, by month (combined)")
    ax.yaxis.set_major_formatter(PCTF)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
    footer(fig, "Source: data/processed/kpi_monthly.csv. Budget = prior-year actual x growth assumption. Negative bars use the critical status colour and are labelled.")
    fig.savefig(OUT / "executive-overview.png")
    plt.close(fig)


# ============================================================================ 2 P&L
def pnl():
    w = load("pnl_weekly", dtype={"account_code": str}, parse_dates=["week_start"])
    acc = load("dim_account", dtype={"account_code": str})
    w = w.merge(acc[["account_code", "pnl_section"]], on="account_code")
    w = w[w.week_start <= "2026-11-23"]
    wk = w.pivot_table(index="week_start", columns="pnl_section", values="amount", aggfunc="sum").fillna(0).tail(13)
    wk["gp"] = wk["Revenue"] + wk["Direct Costs"]
    wk["op"] = wk.gp + wk["Operating Expenses"]
    k = load("kpi_monthly", parse_dates=["month"])
    fig = frame("Weekly & Monthly P&L", "Combined businesses. Weekly view spreads fixed monthly costs evenly across days; monthly totals are unchanged.")
    lw = wk.iloc[-1]; pw = wk.iloc[-2]
    tiles(fig, [("Revenue, week of 23 Nov", money(lw.Revenue), f"{lw.Revenue / pw.Revenue - 1:+.1%} vs prior week"),
                ("Gross profit, week", money(lw.gp), f"{lw.gp / lw.Revenue:.1%} margin"),
                ("Operating profit, week", money(lw.op), f"{lw.op / lw.Revenue:.1%} margin"),
                ("13-week avg operating profit", money(wk.op.mean()), "per week"),
                ("Nov 2026 operating profit", money(k[k.month == "2026-11-01"].operating_profit.sum()), "month, combined")])
    gs = fig.add_gridspec(2, 2, left=0.06, right=0.95, top=0.72, bottom=0.07, hspace=0.42, wspace=0.18)
    ax = fig.add_subplot(gs[0, 0])
    for col, lab, c in (("Revenue", "Revenue", S1), ("gp", "Gross profit", S2), ("op", "Operating profit", S3)):
        ax.plot(wk.index, wk[col], color=c, lw=2, marker="o", ms=4)
        end_label(ax, wk.index[-1], wk[col].iloc[-1], lab, c)
    ax.set_title("Last 13 weeks")
    ax.yaxis.set_major_formatter(USD); ax.set_xlim(right=wk.index[-1] + pd.Timedelta(days=25))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    # waterfall FY2026 YTD
    ax = fig.add_subplot(gs[0, 1])
    y = k[k.month.dt.year == 2026]
    steps = [("Revenue", y.revenue.sum()), ("Direct costs", -y.direct_costs.sum()), ("Gross profit", None), ("Operating\nexpenses", -y.operating_expenses.sum()), ("Operating\nprofit", None)]
    run, xs = 0, []
    for i, (lab, v) in enumerate(steps):
        if v is None:
            ax.bar(i, run, color=S1, width=0.6)
            ax.text(i, run, money(run), ha="center", va="bottom", fontsize=9)
        else:
            bottom = run if v < 0 else 0
            ax.bar(i, abs(v), bottom=run + v if v < 0 else 0, color=S1 if v > 0 else "#9ca3af", width=0.6)
            ax.text(i, max(run, run + v), money(v), ha="center", va="bottom", fontsize=9)
            run += v
    ax.set_xticks(range(len(steps)), [s[0] for s in steps])
    ax.set_title("FY2026 YTD P&L bridge (combined)")
    ax.yaxis.set_major_formatter(USD)
    ax = fig.add_subplot(gs[1, 0])
    for e, (lab, c) in ENT.items():
        d = k[k.entity_id == e]
        ax.plot(d.month, d.operating_margin_pct, color=c, lw=2)
        end_label(ax, d.month.iloc[-1], d.operating_margin_pct.iloc[-1], lab, c)
    ax.axhline(0.12, color=INK2, lw=0.8, ls="--"); ax.text(k.month.min(), 0.125, "12% target", fontsize=8, color=INK2)
    ax.set_title("Operating margin by month"); dates(ax)
    ax.yaxis.set_major_formatter(PCTF); ax.set_xlim(right=k.month.max() + pd.Timedelta(days=120))
    ax = fig.add_subplot(gs[1, 1])
    b = k[k.month.dt.year == 2026].groupby("month")[["operating_profit", "budget_operating_profit"]].sum()
    var = b.operating_profit - b.budget_operating_profit
    ax.bar(b.index, var, width=22, color=[S1 if v >= 0 else CRIT for v in var])
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_title("FY2026 operating profit vs budget ($, combined)")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
    ax.yaxis.set_major_formatter(USD)
    footer(fig, "Source: data/processed/pnl_weekly.csv, kpi_monthly.csv. Same numbers as excel/Weekly_PnL_Report.xlsx and sql/kpi-views.sql (tested).")
    fig.savefig(OUT / "pnl-dashboard.png")
    plt.close(fig)


# ============================================================================ 3 technicians
def technicians():
    t = load("technician_monthly", parse_dates=["month"])
    names = load("dim_technician").set_index("tech_id").tech_name
    s = t[(t.month >= "2026-06-01")].groupby("tech_id").agg(jobs=("jobs", "sum"), cb=("callbacks", "sum"), rev=("net_revenue", "sum"), gp=("gross_profit", "sum")).reset_index()
    s["gp_job"] = s.gp / s.jobs
    s["cb_rate"] = s.cb / s.jobs
    s["label"] = s.tech_id + "  " + s.tech_id.map(names)
    s = s.sort_values("gp_job")
    l = load("location_monthly", parse_dates=["month"])
    jp = load("job_profitability", parse_dates=["invoice_date"])
    j6 = jp[jp.invoice_date >= "2026-06-01"]
    fig = frame("Operational Profitability - Northpoint Appliance Repair", "Jun-Nov 2026. Job gross profit = revenue - parts - technician commission. Location profit adds rent, vehicles and allocated overhead.")
    paid = j6[j6.job_type != "Warranty Callback"]
    tiles(fig, [("Jobs completed", f"{len(j6):,}", f"{(j6.job_type == 'Warranty Callback').sum():,} warranty callbacks"),
                ("Average ticket", f"${paid.revenue.sum() / len(paid):,.0f}", "revenue / paid job"),
                ("Gross profit per job", f"${j6.gross_profit.sum() / len(j6):,.0f}", f"{j6.gross_profit.sum() / j6.revenue.sum():.1%} margin"),
                ("Loss-making jobs", f"{(j6.profitability_flag.isin(['Loss-making', 'Callback (cost only)'])).mean():.1%}", "incl. callbacks"),
                ("Technician payouts", money(j6.commission.sum()), "commission accrued")])
    gs = fig.add_gridspec(2, 2, left=0.13, right=0.96, top=0.72, bottom=0.07, hspace=0.42, wspace=0.32)
    ax = fig.add_subplot(gs[0, 0])
    ax.barh(s.label, s.gp_job, color=S1, height=0.6)
    for y_, v in enumerate(s.gp_job):
        ax.text(v + 2, y_, f"${v:,.0f}", va="center", fontsize=8.5)
    ax.set_title("Gross profit per job by technician"); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax = fig.add_subplot(gs[0, 1])
    s2 = s.sort_values("cb_rate")
    ax.barh(s2.label, s2.cb_rate, color=[CRIT if v > 0.05 else S1 for v in s2.cb_rate], height=0.6)
    ax.axvline(0.05, color=INK2, ls="--", lw=0.8); ax.text(0.051, -0.9, "5% alert", fontsize=8, color=INK2)
    for y_, v in enumerate(s2.cb_rate):
        ax.text(v + 0.002, y_, f"{v:.1%}" + ("  above alert" if v > 0.05 else ""), va="center", fontsize=8.5)
    ax.set_title("Warranty callback rate"); ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(s2.cb_rate.max(), 0.05) * 1.45)
    ax.xaxis.set_major_formatter(PCTF)
    ax = fig.add_subplot(gs[1, 0])
    lname = load("dim_location").set_index("location_id").location_name
    ends = []
    for (lid, c) in zip(["L01", "L02", "L03"], [S1, S2, S3]):
        d = l[l.location_id == lid].copy()
        d["m3"] = d.location_operating_profit.rolling(3, min_periods=1).sum() / d.net_revenue.rolling(3, min_periods=1).sum()
        ax.plot(d.month, d.m3, color=c, lw=2)
        ax.plot([d.month.iloc[-1]], [d.m3.iloc[-1]], "o", ms=5, color=c, mec="white", mew=1.5)
        ends.append([d.m3.iloc[-1], lname[lid], d.month.iloc[-1]])
    ends.sort()
    for i in range(1, len(ends)):
        if ends[i][0] - ends[i - 1][0] < 0.02:
            ends[i][0] = ends[i - 1][0] + 0.02
    for yv, lab, xv in ends:
        ax.annotate(lab, (xv, yv), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color=INK)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_title("Location operating margin (3-month rolling)"); dates(ax)
    ax.yaxis.set_major_formatter(PCTF); ax.set_xlim(right=l.month.max() + pd.Timedelta(days=110))
    ax = fig.add_subplot(gs[1, 1])
    a = j6[j6.job_type == "Repair"].groupby("appliance").agg(rev=("revenue", "mean"), gp=("gross_profit", "mean")).sort_values("gp")
    ax.barh(a.index, a.gp, color=S1, height=0.6)
    for y_, (v, r) in enumerate(zip(a.gp, a.rev)):
        ax.text(v + 2, y_, f"${v:,.0f} GP on ${r:,.0f} ticket", va="center", fontsize=8.5)
    ax.set_title("Repair jobs: average gross profit by appliance"); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    footer(fig, "Source: data/processed/technician_monthly.csv, location_monthly.csv, job_profitability.csv. Allocation rules: docs/financial-kpis.md.")
    fig.savefig(OUT / "technician-performance.png")
    plt.close(fig)


# ============================================================================ 4 creators
def creators():
    c = load("creator_monthly", parse_dates=["month"])
    y = c[c.month >= "2026-01-01"].groupby(["creator_id", "handle"]).agg(cost=("creator_cost", "sum"), rev=("attributed_net_revenue", "sum"), gp=("attributed_gross_profit", "sum"),
                                                                          vids=("videos_published", "sum"), views=("views", "sum")).reset_index()
    y = y[y.cost > 0]
    y["roi"] = (y.gp - y.cost) / y.cost
    y = y.sort_values("roi")
    p = load("product_monthly", parse_dates=["month"])
    pn = load("dim_product").set_index("sku").product_name
    py_ = p[p.month >= "2026-01-01"].groupby("product_sku").agg(nr=("net_revenue", "sum"), cp=("contribution_profit", "sum"), gs=("gross_sales", "sum"), d=("discounts", "sum"), rf=("refunds", "sum")).reset_index()
    py_["cm"] = py_.cp / py_.nr
    py_["rr"] = -py_.rf / (py_.gs + py_.d)
    py_ = py_.sort_values("cm")
    fig = frame("Marketing & Creator Performance - Fernwell Beauty Co.", "Jan-Nov 2026. Attributed revenue = orders using the creator's discount code (code-based, last touch). Not proof of incremental revenue.")
    tiles(fig, [("Creator spend YTD", money(y.cost.sum()), f"{int(y.vids.sum())} videos published"),
                ("Cost per published video", f"${y.cost.sum() / max(1, y.vids.sum()):,.0f}", "fees + commission"),
                ("Attributed net revenue", money(y.rev.sum()), f"ROAS {y.rev.sum() / y.cost.sum():.1f}x"),
                ("Creator ROI (blended)", f"{(y.gp.sum() - y.cost.sum()) / y.cost.sum():+.0%}", "attributed gross profit vs cost"),
                ("Creators with negative ROI", f"{(y.roi < 0).sum()} of {len(y)}", "review contracts")])
    gs = fig.add_gridspec(2, 2, left=0.15, right=0.96, top=0.72, bottom=0.07, hspace=0.42, wspace=0.38)
    ax = fig.add_subplot(gs[0, 0])
    ax.barh(y.handle, y.roi, color=[S1 if v >= 0 else CRIT for v in y.roi], height=0.6)
    ax.axvline(0, color=INK2, lw=0.8)
    for i, v in enumerate(y.roi):
        ax.text(v + (0.05 if v >= 0 else -0.05), i, f"{v:+.0%}", va="center", ha="left" if v >= 0 else "right", fontsize=8.5)
    ax.set_title("Creator ROI"); ax.grid(axis="y", visible=False); ax.xaxis.set_major_formatter(PCTF)
    if "@dewyday" in set(y.handle):
        i = list(y.handle).index("@dewyday")
        ax.text(y.roi.iloc[i] + 0.45, i, "inflated: contract ended Jun,\ncode leaked to coupon sites", va="center", fontsize=7.5, color=INK2)
    lo, hi = y.roi.min(), y.roi.max()
    ax.set_xlim(lo - 0.6, hi + 1.6)
    ax = fig.add_subplot(gs[0, 1])
    ax.scatter(y.cost, y.gp, s=70, color=S1, edgecolor="white", linewidth=1.5, zorder=3)
    m = max(y.cost.max(), y.gp.max()) * 1.05
    ax.plot([0, m], [0, m], color=INK2, lw=0.8, ls="--")
    ax.text(m * 0.7, m * 0.64, "break-even", fontsize=8, color=INK2, rotation=0)
    for r in y.itertuples():
        if r.cost > 12000 or r.gp > 12000 or r.handle == "@dewyday":
            ax.annotate(r.handle, (r.cost, r.gp), xytext=(5, 4), textcoords="offset points", fontsize=8, color=INK)
    ax.set_title("Creator cost vs attributed gross profit")
    ax.xaxis.set_major_formatter(USD); ax.yaxis.set_major_formatter(USD)
    ax.set_xlabel("creator cost"); ax.set_ylabel("attributed gross profit")
    ax = fig.add_subplot(gs[1, 0])
    labels = [f"{pn[s]}" for s in py_.product_sku]
    ax.barh(labels, py_.cm, color=[S1 if v >= 0.15 else CRIT for v in py_.cm], height=0.6)
    for i, (v, rr) in enumerate(zip(py_.cm, py_.rr)):
        ax.text(max(v, 0) + 0.01, i, f"{v:.0%}  (refunds {rr:.1%})", va="center", fontsize=8.5)
    ax.set_title("Product contribution margin after creator cost"); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(PCTF); ax.set_xlim(min(0, py_.cm.min()) - 0.05, py_.cm.max() + 0.25)
    ax = fig.add_subplot(gs[1, 1])
    mm = c.groupby("month")[["creator_cost", "attributed_net_revenue"]].sum()
    ax.plot(mm.index, mm.attributed_net_revenue, color=S1, lw=2)
    ax.plot(mm.index, mm.creator_cost, color=S2, lw=2)
    end_label(ax, mm.index[-1], mm.attributed_net_revenue.iloc[-1], "Attributed revenue", S1)
    end_label(ax, mm.index[-1], mm.creator_cost.iloc[-1], "Creator cost", S2)
    pk = mm.attributed_net_revenue.idxmax()
    ax.annotate("viral lip-oil video\n(2.4M views)", (pk, mm.attributed_net_revenue.max()), xytext=(-110, -10), textcoords="offset points", fontsize=8.5, color=INK2,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.set_title("Creator cost and attributed revenue by month"); dates(ax)
    ax.yaxis.set_major_formatter(USD); ax.set_xlim(right=mm.index[-1] + pd.Timedelta(days=150))
    footer(fig, "Source: data/processed/creator_monthly.csv, product_monthly.csv. Code leakage (orders on a code with no recent content) is flagged in the exception log.")
    fig.savefig(OUT / "creator-performance.png")
    plt.close(fig)


# ============================================================================ 5 expense & payment monitoring
def monitoring():
    ex = load("exception_log", parse_dates=["txn_date"])
    inv = load("recon_ar_invoice_status")
    pay = load("recon_ar_payment_matches", parse_dates=["txn_date"])
    gl = load("fact_gl", dtype={"account_code": str}, parse_dates=["posting_date"])
    acc = load("dim_account", dtype={"account_code": str}).set_index("account_code")
    fig = frame("Expense & Payment Monitoring", "Reconciliation results across both businesses, as of 30 Nov 2026. Every item links to a row in data/processed/exception_log.csv.")
    real = pay[(pay.txn_type == "Payment") & (pay.match_status != "Duplicate export row - excluded")]
    ar = inv[inv.ar_balance > 0.005]
    hi = ex[ex.severity == "High"]
    tiles(fig, [("Payments auto-matched", f"{real.match_status.str.startswith('Matched').mean():.2%}", f"{len(real):,} receipts, 5 sources"),
                ("Unmatched receipts", f"{(real.match_status == 'Unmatched').sum()}", money(real[real.match_status == 'Unmatched'].gross_amount.sum())),
                ("Duplicates caught", f"{len(ex[ex.exception_type.str.contains('Duplicate')])}", "export rows, payments, invoices, charges"),
                ("Open receivables", money(ar.ar_balance.sum()), f"{(ar.aging_bucket == '90+').sum()} invoices 90+ days"),
                ("High-severity exceptions", f"{len(hi)}", money(hi.amount.abs().sum()))])
    gs = fig.add_gridspec(2, 2, left=0.2, right=0.96, top=0.72, bottom=0.07, hspace=0.42, wspace=0.45)
    ax = fig.add_subplot(gs[0, 0])
    keep = ["Unmatched receipt", "Duplicate customer payment / overpayment", "Duplicate export row", "Cash deposit shortage", "Supplier invoice variance",
            "Duplicate supplier payment", "Payout does not match commission", "Possible duplicate vendor charge", "Creator invoice audit failure",
            "Duplicate creator invoice", "3PL invoice variance", "Charged after cancellation", "Duplicate subscription charge", "Creator code used with no recent content"]
    e = ex[ex.exception_type.isin(keep)].groupby("exception_type").amount.agg(["count", "sum"]).sort_values("sum")
    ax.barh(e.index, e["sum"].abs(), color=S1, height=0.6)
    for i, (n, v) in enumerate(zip(e["count"], e["sum"].abs())):
        ax.text(v * 1.02 + 50, i, f"{money(v)}  ({n})", va="center", fontsize=8.5)
    ax.set_title("Money at risk by exception type (amount, count)"); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(USD); ax.set_xlim(0, e["sum"].abs().max() * 1.35)
    ax.tick_params(axis="y", labelsize=8.5)
    ax = fig.add_subplot(gs[0, 1])
    buckets = ["0-30", "31-60", "61-90", "90+"]
    ag = ar.groupby(["aging_bucket", "customer_type"]).ar_balance.sum().unstack(fill_value=0).reindex(buckets).fillna(0)
    left = np.zeros(len(ag))
    for ct, c in zip(["Residential", "Property Manager"], [S1, S2]):
        if ct in ag:
            ax.barh(buckets, ag[ct], left=left, color=c, height=0.6, label=ct, edgecolor="white", linewidth=2)
            left += ag[ct].values
    for i, v in enumerate(left):
        ax.text(v + 300, i, money(v), va="center", fontsize=9)
    ax.invert_yaxis(); ax.legend(frameon=False, loc="lower right", fontsize=9)
    ax.set_title("Receivables aging - appliance repair"); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(USD); ax.set_xlim(0, left.max() * 1.25)
    ax = fig.add_subplot(gs[1, 0])
    g = gl[(gl.posting_date >= "2026-01-01") & gl.account_code.str.startswith("6")]
    g = g.groupby(["account_code"]).amount.sum().mul(-1).sort_values()
    g.index = [acc.loc[a, "account_name"] for a in g.index]
    ax.barh(g.index, g.values, color=S1, height=0.6)
    for i, v in enumerate(g.values):
        ax.text(v + 2000, i, money(v), va="center", fontsize=8.5)
    ax.set_title("Operating expenses by category, FY2026 YTD (both businesses)"); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(USD); ax.set_xlim(0, g.max() * 1.2); ax.tick_params(axis="y", labelsize=8.5)
    ax = fig.add_subplot(gs[1, 1])
    r = real.assign(m=real.txn_date.dt.to_period("Q").dt.to_timestamp()).groupby(["m", "source"]).gross_amount.sum().unstack(fill_value=0)
    share = r.div(r.sum(axis=1), axis=0)
    order = ["Square", "Zelle", "Check", "Cash", "Venmo"]
    bottom = np.zeros(len(share))
    for src, c in zip(order, [S1, S2, S3, S4, "#ee7fac"]):
        ax.bar(share.index, share[src], bottom=bottom, width=70, color=c, label=src, edgecolor="white", linewidth=2)
        bottom += share[src].values
    ax.legend(frameon=False, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.08), fontsize=8.5)
    ax.set_title("Customer receipts by payment source (share, quarterly)"); dates(ax)
    ax.yaxis.set_major_formatter(PCTF); ax.set_ylim(0, 1)
    footer(fig, "Matching rules: exact invoice reference -> name + amount -> partial / short-pay -> repeat payment -> surname + amount. Duplicate export rows are excluded from cash.")
    fig.savefig(OUT / "expense-payment-monitoring.png")
    plt.close(fig)


# ============================================================================ Excel render (LibreOffice)
def excel_screenshot(book="Finance_KPI_Dashboard.xlsx", sheet="Dashboard", area="A1:P52", out_name="excel-kpi-dashboard.png"):
    """Render one tab of a real Excel workbook to PNG via LibreOffice (headless)."""
    from openpyxl import load_workbook
    src = ROOT / "excel" / book
    if not shutil.which("soffice") or not shutil.which("pdftoppm"):
        print("  LibreOffice/pdftoppm not available - skipping Excel render")
        return
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "dash.xlsx"
        wb = load_workbook(src)
        for ws in wb.worksheets:
            if ws.title != sheet:
                ws.sheet_state = "hidden"
        d = wb[sheet]
        d.page_setup.orientation = "landscape"
        d.page_setup.fitToWidth, d.page_setup.fitToHeight = 1, 1
        d.sheet_properties.pageSetUpPr.fitToPage = True
        d.print_area = area
        wb.active = wb.sheetnames.index(sheet)
        wb.save(tmp)
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", td, str(tmp)], capture_output=True, timeout=240)
        pdf = Path(td) / "dash.pdf"
        if not pdf.exists():
            print("  Excel render failed")
            return
        subprocess.run(["pdftoppm", "-png", "-r", "130", "-f", "1", "-l", "1", str(pdf), str(Path(td) / "page")], check=True)
        page = sorted(Path(td).glob("page*.png"))[0]
        dst = OUT / out_name
        if shutil.which("convert"):
            subprocess.run(["convert", str(page), "-trim", "-bordercolor", "white", "-border", "30", str(dst)], check=True)
        else:
            shutil.copy(page, dst)
        print(f"  dashboards/{out_name} (LibreOffice render of {book} / {sheet})")


def main():
    OUT.mkdir(exist_ok=True)
    for f in (executive, pnl, technicians, creators, monitoring):
        f()
        print(f"  rendered {f.__name__}")
    excel_screenshot()
    excel_screenshot("Weekly_PnL_Report.xlsx", "Technician Page", "A1:U33", "excel-technician-page.png")
    excel_screenshot("Weekly_PnL_Report.xlsx", "Weekly Cash Flow", "A1:P48", "excel-weekly-cash-flow.png")


if __name__ == "__main__":
    main()
