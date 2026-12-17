# Requirement coverage matrix

This matrix maps the requirements of three typical finance analytics roles to the parts of this
repository that demonstrate them. Status uses three levels:

* **Built**: working code or a working workbook that runs on the synthetic data and is tested.
* **Partial**: built, but with a limit noted in the last column.
* **Design only**: documented approach, nothing executable.

All data is synthetic. Nothing here describes work done for a real client.

---

## Job 1: Finance & Data Manager (creator-led consumer brand)

| Requirement | Where it is demonstrated | Status | Notes |
|---|---|---|---|
| Transaction monitoring | `python/reconciliation.py` expense exceptions (duplicate vendor charge within 5 days, high-value one-offs, uncategorized); `exception_log.csv`; Expense & Payment Monitoring dashboard | Built | 715 exceptions with severity, status and suggested action |
| Invoice reconciliation | Creator invoice audit (rate, unpublished video, commission on gross, duplicates); 3PL invoice vs order count; Shopify payout vs orders | Built | All 7 planted beauty-brand issues are found (tests) |
| Expense categorization | `data/reference/expense_rules.csv` (priority-ordered rules) applied in `data_processing.py`; unmatched lines go to 6099 "Needs review" | Built | Rules are data, not code, so finance can edit them |
| Creator payments | `recon_bb_creator_invoices.csv`, `Payment_Reconciliation.xlsx` Creators and Creator Audit sheets, `06_creator_payout_tracker.csv` | Built | Flat fee on publish, commission on attributed orders, reversal on refund |
| Subscription tracking | `recon_bb_subscriptions.csv` / `_charges.csv`: charge after cancel, duplicate charge, renewals due, unused seats | Built | |
| Cash flow | `fact_cash.csv` (direct method), `balances_monthly.csv`, `v_cash_flow_monthly`, Weekly Cash Flow sheet (13 weeks by category, opening and closing cash) | Built | Cash roll-forward checked every month (SQL check 14); weekly closing cash ties to month-end cash (test) |
| Weekly / monthly P&L | `pnl_weekly.csv`, `pnl_monthly.csv`, `Weekly_PnL_Report.xlsx` | Built | Weekly view prorates fixed monthly costs by day and ties to monthly (SQL check 10) |
| Product profitability | `product_monthly.csv` (contribution after COGS, fulfilment, fees, refunds); `v_product_direct_pnl`; Creators & Products sheet | Built | SPF has 22.5% contribution vs about 49% average |
| Creator profitability | `creator_monthly.csv`, `v_creator_roi`, Marketing & Creator dashboard | Built | Code-based last-touch attribution, labelled as such; not proof of incrementality |
| Marketing KPIs | ROAS-style creator ROI, cost per attributed order, views, orders per code, discount cost | Built | |
| Forecasting / budget | `fact_budget.csv` (prior year x growth + planned items), Budget vs Actual sheet, `v_budget_vs_actual` | Partial | A driver-based budget, not a statistical forecast |
| Month-end close | `Payment_Reconciliation.xlsx` (Nov 2026 close pack), `docs/automation.md` close checklist, 15 SQL validation checks | Built | |
| Automation / AI | Python pipeline end to end, Apps Script matcher, VBA helpers, scheduling design in `docs/automation.md` | Partial | No live integrations; AI is limited to a documented design for exception triage |

## Job 2: Financial Reporting Specialist (home services, multi-location)

| Requirement | Where it is demonstrated | Status | Notes |
|---|---|---|---|
| Weekly P&L | `Weekly_PnL_Report.xlsx` (week selector, vs prior week, 13-week trend) | Built | |
| Technician profitability | `technician_monthly.csv`, `v_technician_scorecard`, Technicians sheet, Technician Weekly sheet, one-page Technician Page with selector | Built | Finds T07: GP/job $160 vs about $190, parts 25.9% of revenue |
| Job-level profitability | `job_profitability.csv` (revenue, parts cost, commission, GP per job) | Built | Ties to GL (SQL check 15) |
| Revenue / payment reconciliation | 5-rule matching engine across Square, Zelle, Venmo, cash/check; `Payment_Reconciliation.xlsx` Summary with AR roll-forward | Built | 99.92% auto-match; 18 unmatched ($4.5k) left for review |
| Partial payments, refunds, fees, duplicates | Invoice status engine, refund handling, Square fees, export-duplicate detection | Built | |
| Parts and labour analysis | Parts % of revenue, supplier price change (Apex +8%), supplier invoice vs payment recon | Built | Apex increase cost about $24.8k in 2026 |
| Average ticket | KPI tiles and `kpi_monthly.csv` (`revenue_per_unit`) | Built | |
| Location performance | `location_monthly.csv` with rent, vehicles and overhead allocation | Built | Frisco: 8.2% margin in 2025, 18.0% in 2026 |
| Google Sheets | `google-sheets/templates/*.csv`, `setup-guide.md` with formulas, `apps-script/reconcile.gs` | Partial | Templates and formulas are documented; the Apps Script was not executed |
| Simple dashboards | Excel Dashboard sheet, rendered previews in `dashboards/` | Built | |

## Job 3: Excel KPI Dashboard Specialist

| Requirement | Where it is demonstrated | Status | Notes |
|---|---|---|---|
| Advanced formulas | About 41k live formulas: SUMIFS, COUNTIFS, INDEX/MATCH, EDATE, IFERROR | Built | Recalculated with 0 errors; tests read values back |
| Dynamic dashboards | Entity and month selectors drive every tile, table and chart on `Dashboard` | Built | |
| Conditional formatting | Variance colouring, margin vs target, exception severity, aging buckets | Built | |
| Data validation | Drop-down selectors fed from the `Lists` sheet | Built | |
| Power Query | `power-bi/power-query/*.pq` (M code usable in Excel or Power BI) | Partial | Workbooks ship with data in `Data_*` sheets; the M queries are provided but not connected inside the .xlsx |
| Pivot tables | Formula-driven summary tables instead | Partial | No native PivotTables (openpyxl cannot create them); setup steps in `docs/project-guide.md` |
| KPI tracking | KPI tiles, 12-month trend charts, target cell | Built | |
| Data refresh | Re-run `python python/run_pipeline.py`; `RefreshAll` macro for Power Query use | Built | |
| VBA where appropriate | `excel/vba/FinanceDashboardTools.bas` (refresh, PDF export, monthly board pack) | Partial | Not executed: the build environment has no Microsoft Excel |

---

## What the project deliberately does not claim

* No live connection to Housecall Pro, Square, Shopify, TikTok Shop, QuickBooks or banks. The
  source files imitate their exports.
* No measured savings. The findings (for example the T07 gap) are amounts inside the synthetic
  scenario, not results achieved for anyone.
* Creator attribution is last-touch by discount code. It does not prove that a creator caused
  incremental sales.
