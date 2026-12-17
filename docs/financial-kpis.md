# Financial definitions and KPIs

One set of definitions, implemented four times: Python (`python/build_financials.py`), SQL
(`sql/kpi-views.sql`), Excel (formulas in `excel/`) and DAX (`power-bi/dax-measures.md`).
`tests/test_sql.py` and `tests/test_excel.py` check that the Python, SQL and Excel numbers agree.

## Basis of accounting

| | Accrual basis (P&L) | Cash basis (cash flow) |
|---|---|---|
| Service revenue | invoice date | payment date |
| Product revenue | order date | Shopify payout / TikTok settlement date |
| Refunds | refund date (contra revenue) | refund date |
| Parts cost | job date (+ supplier freight on supplier invoice date) | supplier payment date |
| Technician commission | job date | bi-weekly payout date |
| Product COGS | order date (units x unit cost) | inventory purchase-order deposit and balance dates |
| Fulfilment | order date at contract rates; storage on the 1st | 3PL invoice payment date |
| Creator fees | video publication date; commission on order date, reversed on refund | creator payment date |
| Bad debt | month end when a residential invoice reaches 120 days unpaid | none (no cash moves) |
| Owner distributions, sales tax | not in P&L | cash date |

The difference is why the beauty brand can be profitable while cash falls before Black Friday
(inventory bought ahead), and why the appliance business carries receivables from slow-paying
property managers.

**Balance proof.** Every month, for each business:
`cash + receivables + undeposited cash + inventory - payables - customer credits - sales tax payable`
equals `opening equity + cumulative operating profit - owner distributions + contributions`.
The largest difference over 70 entity-months is $0.59 (rounding). See `balances_monthly.csv`.

## Chart of accounts

`data/reference/chart_of_accounts.csv`. Amounts are stored signed: revenue positive, costs negative.

| Section | Accounts |
|---|---|
| Revenue | 4000 labour, 4010 service call fees, 4020 parts, 4090 discounts, 4095 refunds (AR); 4100 product sales, 4110 shipping income, 4190 discounts, 4195 returns (BB) |
| Direct costs | 5000 parts (+freight), 5010 technician commission (AR); 5100 COGS, 5105 inventory write-offs, 5110 fulfilment & postage (BB); 5120 payment processing & platform fees (both) |
| Operating expenses | 6000 rent, 6010 salaries & payroll taxes, 6020 vehicles, 6030 insurance, 6040 software, 6050 advertising, 6060 creator content, 6070 samples & PR, 6080 professional fees, 6090 one-off costs, 6095 bad debt, 6099 other |

## P&L KPIs

| KPI | Definition |
|---|---|
| Revenue | sum of revenue accounts (net of discounts and refunds, excluding sales tax) |
| Direct costs | sum of direct-cost accounts, shown positive |
| Gross profit | revenue - direct costs |
| Gross margin % | gross profit / revenue |
| Operating expenses | sum of 6xxx accounts, shown positive |
| Operating profit | gross profit - operating expenses |
| Operating margin % | operating profit / revenue |
| Total expenses | direct costs + operating expenses |
| MoM % | (this month - prior month) / prior month |
| Budget variance | actual - budget (only where a budget exists: FY2025 and FY2026) |

**Weekly P&L.** Weeks run Monday to Sunday. Variable revenue and costs use their posting date.
Fixed monthly costs (accounts flagged `prorate_weekly`: rent, salaries, vehicles, insurance,
software, professional fees) are spread evenly over the days of the month, so a week that
contains the 1st does not look worse than other weeks. Monthly totals are unchanged (tested).

**Budget.** `FY budget = prior-year actual (same month, same account) x (1 + growth)`, with growth
by section in `data/reference/budget_assumptions.csv`, one-off costs budgeted only where planned
(`budget_planned_items.csv`) and bad debt at 0.8% of revenue. Simple, and a realistic small-business
method; its weakness shows up in FY2026, when the beauty brand's budget is inflated by the viral
August 2025.

## Balance KPIs

| KPI | Definition |
|---|---|
| Cash balance | opening cash + all direct-method cash movements to the date |
| Accounts receivable (AR) | issued invoice totals (incl. tax) - payments applied - write-offs |
| Platform receivable (BB) | order totals - platform fees - refunds not yet paid out |
| Inventory (BB) | opening + purchase orders received - COGS - samples - write-offs |
| Aging buckets | days since invoice date at the as-of date: 0-30, 31-60, 61-90, 90+ |

## Appliance repair operations

| KPI | Definition |
|---|---|
| Jobs completed | all jobs, including warranty callbacks |
| Average ticket | job revenue / jobs excluding warranty callbacks |
| Job gross profit | revenue - parts cost - technician commission |
| Gross profit per job | job gross profit / jobs (callbacks included, so callbacks lower it) |
| Technician margin % | job gross profit / job revenue (net of refunds in the monthly scorecard) |
| Callback rate | warranty callbacks / jobs; alert above 5% for a technician-quarter with at least 60 jobs |
| Loss-making job | negative gross profit, or a warranty callback |
| Location operating profit | location gross profit - rent (direct) - vehicle costs (allocated by technician count) - other overhead (allocated by revenue share) |

## Beauty brand

| KPI | Definition |
|---|---|
| Orders, AOV | orders; revenue / orders |
| Product net revenue | product sales - discounts - returns + allocated shipping income |
| Product gross profit | net revenue - COGS - allocated fulfilment - allocated payment fees |
| Contribution profit | product gross profit - creator cost for that product (video fees by featured product, commission by line) |
| Refund rate | returns / (product sales - discounts) |
| Creator cost | contract fee per published video + commission on attributed net revenue, reversed on refunds |
| Attributed revenue | net revenue of orders using the creator's discount code |
| Attributed gross profit | attributed revenue - COGS - fulfilment - fees on those orders |
| Creator ROI | (attributed gross profit - creator cost) / creator cost |
| ROAS | attributed revenue / creator cost |
| Cost per content asset | creator cost / videos published |

**Attribution assumption.** Code-based, last touch. An order is attributed to a creator only when
it used that creator's code. This **overstates** when codes leak to coupon sites (flagged in the
exception log) and **understates** halo effects: viewers who buy without a code, or later. It
measures *attributable* revenue, not *incremental* revenue; proving incrementality would need
holdout tests or geo experiments, which this project does not claim.

## Reconciliation rules

| Rule | Detail |
|---|---|
| Payment standardization | one schema for Square, Zelle, Venmo, cash, check: date, payer, gross, fee, net, memo, invoice reference |
| Invoice reference | regex on memo: `HCP-12345`, `HCP-12345-R`, `invoice 12345`, `#12345`, `inv 12345` |
| Duplicate export rows | same source transaction id twice in an export: second copy excluded from cash |
| Matching order | 1 exact reference (void -> replacement) · 2 customer name + exact open amount · 3 customer name with a single open invoice, or an 85-99% short-pay · 4 repeat payment on an already-paid invoice within 10 days (overpayment) · 5 surname + amount within 30 days · otherwise unmatched |
| Applied amount | min(payment, open balance); any excess is an overpayment (customer credit) |
| Write-off | residential, open 120 days after invoice date, written off at that month end; property managers are escalated, not written off |
| Supplier invoices | invoice vs parts used on jobs that week + $15 freight; payments vs invoice (count and amount) |
| Technician payouts | commission recalculated from jobs in the period vs amount paid |
| Creator invoices | videos billed vs published (content log), rate vs contract, commission vs net-of-refund calculation, duplicates by creator and month, unpaid after 15 days |
| 3PL | orders billed vs orders shipped; amount vs rate card |
| Subscriptions | charges after cancellation, two charges in one month, unused seats, annual renewals within 45 days |
| Expenses | keyword rules in `data/reference/expense_rules.csv`; unmatched lines default to 6099 and are flagged; large one-off lines (>= $2,500, > 3x the account's typical transaction, not recurring) flagged; same vendor and amount within 5 days flagged |
