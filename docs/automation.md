# Automation

What is automated today in this repository, and how it would be scheduled in a real business.
**None of the integrations below are live.** The repository runs on exported files.

## Automated today (runs in this repo)

| Step | Script | Output |
|---|---|---|
| Parse and standardize 28 source files | `python/data_processing.py` | `stg_*` tables |
| Categorize bank and card lines by rule | `data_processing.py` + `data/reference/expense_rules.csv` | `stg_expenses.csv` with account and `needs_review` flag |
| Match payments to invoices (5 rules) | `python/reconciliation.py` | `recon_ar_payment_matches.csv`, invoice status and aging |
| Audit suppliers, payouts, creators, 3PL, payouts, subscriptions | `reconciliation.py` | `recon_*` files |
| Raise exceptions with severity and suggested action | `reconciliation.py` | `exception_log.csv` |
| Build GL, cash flow, balances, P&L, KPIs, budget | `python/build_financials.py` | `fact_*`, `*_monthly`, `pnl_weekly` |
| Validate the numbers | `python/run_sql.py`, `pytest` | `sql_validation_results.csv`, test report |
| Rebuild Excel, Sheets templates and images | `build_excel.py`, `build_sheets_templates.py`, `render_dashboards.py` | `excel/`, `google-sheets/templates/`, `dashboards/` |

One command runs all of it: `python python/run_pipeline.py`.

## Weekly and month-end routine (proposed)

**Every Monday (weekly P&L)**

1. Export last week's files from each system into a dated folder (or let a connector drop them).
2. Run the pipeline.
3. If any SQL check fails, stop and fix before sharing.
4. Review new High exceptions (unmatched payments, duplicate charges, payout variances).
5. Share `Weekly_PnL_Report.xlsx` or the Power BI report.

**Month-end close (by working day 5)**

| Day | Task | Evidence in this repo |
|---|---|---|
| WD1 | All exports in; bank feeds complete | Receipts-by-source proof in `Payment_Reconciliation.xlsx` Summary (TIES) |
| WD1-2 | Clear unmatched payments; apply credits; review short-pays | Payments sheet, Unmatched filter |
| WD2 | Supplier statements vs invoices and payments | Supplier AP sheet |
| WD2 | Technician payouts vs commission earned | Tech Payouts sheet |
| WD3 | Creator invoices vs contract and content log; 3PL vs orders | Creator Audit, `recon_bb_tpl_invoices.csv` |
| WD3 | Subscriptions: charges after cancel, duplicates, renewals | Subscriptions sheets |
| WD4 | Write-offs over 120 days; AR roll-forward | Summary: RECONCILED |
| WD4 | Balance proof, cash roll-forward, weekly = monthly | SQL checks 07, 08, 10, 14 |
| WD5 | P&L vs budget commentary; KPI dashboard | `Finance_KPI_Dashboard.xlsx` |

## How it could be scheduled (design only)

| Option | Fits when | Notes |
|---|---|---|
| Windows Task Scheduler or cron on the finance PC | One person, files in a synced folder | Simplest; runs `run_pipeline.py --skip-generate` on new exports |
| GitHub Actions on a private repo | Files can be stored in the repo or fetched with secrets | Runs tests on every change too |
| Zapier / Make / Power Automate | Need to pull files from email or cloud drives | Moves files only; the logic stays in Python |
| Google Apps Script time trigger | Team works in Google Sheets | `google-sheets/apps-script/reconcile.gs` (untested) shows the matching rules in Sheets |

Real API connections would replace the export step: Housecall Pro, Square, Shopify and TikTok
Shop all offer APIs, and bank data is usually reached through an aggregator or the accounting
system. Each needs credentials stored as secrets, never in the repository.

## Where AI could help (design only, not built)

* Suggest an account for transactions that no rule matches (6099 "Needs review"), with a human
  accepting each suggestion and the accepted pattern added to `expense_rules.csv`.
* Draft the monthly variance commentary from `v_budget_vs_actual` for a person to edit.
* Read creator invoice PDFs into the invoice table.

Each of these keeps a person approving the output. None are implemented here.
