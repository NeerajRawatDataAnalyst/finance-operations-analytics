# Power BI report specification

Six pages, one per management question. The PNG previews in `dashboards/` were rendered from the
same data and measure definitions to show the intended layout; they are not Power BI screenshots.

Global: slicers in one row at the top of every page (Entity, Date range), synced across pages.
Theme `finance-operations-theme.json`. Cards first, trends second, detail tables last.
Every page title uses the `Report Title` measure.

## Page 1: Executive Finance Overview
*Question: how is the business doing this month, in 30 seconds?*

| Visual | Fields / measures | Notes |
|---|---|---|
| 6 KPI cards | Revenue, Total Expenses, Gross Profit, Operating Profit, Operating Margin %, Cash Balance | card reference label: MoM % / vs budget |
| 2 KPI cards | Receivables, Revenue vs Budget % | font colour via `Margin Colour` / `Budget Variance Flag` |
| Line chart | Revenue by month, legend Entity | 24 months; budget as dashed line |
| Column chart | Operating Profit by month | conditional colour: negative = critical red |
| Line chart | Cash Balance by month, legend Entity | |
| Column chart | Revenue vs Budget % by month (FY2026) | diverging colours, data labels |

Preview: `dashboards/executive-overview.png`

## Page 2: Weekly & Monthly P&L
*Question: what changed this week and against budget?*

| Visual | Fields / measures |
|---|---|
| Matrix | rows `dim_account[pnl_section]` > `account_name`; columns: Weekly Revenue / this week, prior week, 4-week average, change |
| Line chart | last 13 weeks: Weekly Revenue, Gross Profit, Operating Profit |
| Waterfall | Revenue > Direct Costs > Operating Expenses > Operating Profit, FY YTD |
| Matrix | monthly P&L: rows accounts, columns months, values `P&L Display` |
| Column chart | Operating Profit vs Budget by month |

Preview: `dashboards/pnl-dashboard.png`

## Page 3: Operational Profitability (appliance repair)
*Question: which technicians, jobs and locations make money?*

| Visual | Fields / measures |
|---|---|
| Cards | Jobs, Average Ticket, Gross Profit per Job, Loss-making Jobs, Technician Payouts |
| Bar chart | Gross Profit per Job by technician (sorted) |
| Bar chart | Callback Rate % by technician, constant line at 5%, red above |
| Line chart | Location Operating Margin % by month, legend location |
| Table | technician scorecard: Jobs, Job Revenue, Parts Cost, Technician Payouts, Job Gross Profit, Technician Margin %, Callback Rate % with data bars |
| Drill-through | to a Job detail page (job id, appliance, revenue, parts, commission, flag) |

Preview: `dashboards/technician-performance.png`

## Page 4: Marketing & Creator Performance (beauty brand)
*Question: which creators and products earn their cost?*

| Visual | Fields / measures |
|---|---|
| Cards | Creator Cost, Cost per Video, Attributed Revenue, ROAS, Creator ROI % |
| Bar chart | Creator ROI % by creator, diverging colours |
| Scatter | Creator Cost (x) vs Attributed Gross Profit (y), break-even reference line |
| Bar chart | Contribution Margin % by product with Refund Rate % in tooltip |
| Line chart | Creator Cost and Attributed Revenue by month |
| Text box | attribution caveat: code-based last touch, not incrementality |

Preview: `dashboards/creator-performance.png`

## Page 5: Expense & Payment Monitoring
*Question: where is money leaking or stuck?*

| Visual | Fields / measures |
|---|---|
| Cards | Auto-match Rate %, Unmatched Receipts, Duplicate Payment Alerts, AR Balance, High Severity Exceptions |
| Bar chart | Money at Risk by exception type |
| Stacked bar | AR Balance by aging bucket and customer type |
| Bar chart | Operating Expenses by account |
| 100% stacked column | Receipts by payment source by quarter |
| Table | exception log filtered to High severity, with suggested action |
| Table | subscriptions with renewal in next 45 days and unused seats |

Preview: `dashboards/expense-payment-monitoring.png`

## Page 6: Excel KPI Dashboard (companion)
The Excel workbook `excel/Finance_KPI_Dashboard.xlsx` is the offline version of pages 1, 3 and 4
for users without Power BI licences. Render: `dashboards/excel-kpi-dashboard.png`.

## Interactions and testing checklist
- [ ] Entity slicer filters every visual; RLS roles return only their entity
- [ ] Month slicer: KPI cards show the selected month; trends show the trailing 12/24 months
- [ ] Nov 2026 / All entities: Revenue $519,237; Operating Profit $90,841; Cash $853,329
- [ ] FY2026 YTD: Revenue $5.06M; Operating Profit $739k
- [ ] Technician table totals equal `job_profitability.csv` totals for the period
- [ ] Exception counts equal `exception_log.csv` (715 rows)
