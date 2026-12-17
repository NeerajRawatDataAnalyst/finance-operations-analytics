# DAX measures

These measures implement the same definitions as `docs/financial-kpis.md`, `sql/kpi-views.sql`
and the Excel workbooks. Table and column names match the Power Query scripts in
`power-bi/power-query/` and the model in [`data-model.md`](data-model.md).

> **Status:** the measures are written for the documented model but have **not** been executed
> in Power BI Desktop as part of this repository (no `.pbix` is included; see the README's
> *Incomplete deliverables*). The numbers they should return are the ones in
> `data/processed/kpi_monthly.csv`, which the SQL and Excel layers are tested against.

Conventions: `fact_gl[amount]` is signed (revenue +, costs -). Cost measures return positive
numbers. All measures live in a dedicated `_Measures` table.

## 1. Core P&L

```DAX
Revenue =
CALCULATE ( SUM ( fact_gl[amount] ), dim_account[pnl_section] = "Revenue" )

Direct Costs =
- CALCULATE ( SUM ( fact_gl[amount] ), dim_account[pnl_section] = "Direct Costs" )

Gross Profit = [Revenue] - [Direct Costs]

Operating Expenses =
- CALCULATE ( SUM ( fact_gl[amount] ), dim_account[pnl_section] = "Operating Expenses" )

Operating Profit = [Gross Profit] - [Operating Expenses]

Total Expenses = [Direct Costs] + [Operating Expenses]

Gross Margin % = DIVIDE ( [Gross Profit], [Revenue] )

Operating Margin % = DIVIDE ( [Operating Profit], [Revenue] )

-- Signed amount for a P&L matrix with dim_account on rows (costs shown negative)
P&L Amount = SUM ( fact_gl[amount] )

-- Display version: costs as positive numbers, subtotal rows via ISINSCOPE
P&L Display =
VAR _sec = SELECTEDVALUE ( dim_account[pnl_section] )
RETURN
    SWITCH (
        TRUE (),
        NOT ISINSCOPE ( dim_account[pnl_section] ), [Operating Profit],
        _sec = "Revenue", [Revenue],
        _sec = "Direct Costs", [Direct Costs],
        _sec = "Operating Expenses", [Operating Expenses]
    )
```

## 2. Time intelligence

`dim_date` is marked as the date table (`dim_date[date]`).

```DAX
Revenue PM = CALCULATE ( [Revenue], DATEADD ( dim_date[date], -1, MONTH ) )

Revenue MoM % = DIVIDE ( [Revenue] - [Revenue PM], [Revenue PM] )

Revenue PY = CALCULATE ( [Revenue], SAMEPERIODLASTYEAR ( dim_date[date] ) )

Revenue YoY % = DIVIDE ( [Revenue] - [Revenue PY], [Revenue PY] )

Revenue YTD = TOTALYTD ( [Revenue], dim_date[date] )

Operating Profit YTD = TOTALYTD ( [Operating Profit], dim_date[date] )

Operating Profit PM = CALCULATE ( [Operating Profit], DATEADD ( dim_date[date], -1, MONTH ) )

-- Weekly: dim_date[week_start] on the axis; previous week and 4-week average
Revenue PW =
VAR _wk = MAX ( dim_date[week_start] )
RETURN CALCULATE ( [Revenue], ALL ( dim_date ), dim_date[week_start] = _wk - 7 )

Operating Profit 4W Avg =
VAR _wk = MAX ( dim_date[week_start] )
RETURN
    DIVIDE (
        CALCULATE ( [Operating Profit], ALL ( dim_date ),
            dim_date[week_start] >= _wk - 28, dim_date[week_start] <= _wk - 7 ),
        4
    )
```

Weekly note: the GL holds fixed monthly costs on their posting date. For a weekly P&L that
matches `pnl_weekly.csv`, load `pnl_weekly.csv` as `fact_pnl_weekly` (already pro-rated by day)
and point the weekly page at it with the same measure pattern:

```DAX
Weekly Revenue =
CALCULATE ( SUM ( fact_pnl_weekly[amount] ), dim_account[pnl_section] = "Revenue" )
```

## 3. Budget

```DAX
Budget Revenue =
CALCULATE ( SUM ( fact_budget[budget_amount] ), dim_account[pnl_section] = "Revenue" )

Budget Operating Profit = SUM ( fact_budget[budget_amount] )      -- signed, so the sum is profit

Revenue vs Budget = IF ( [Budget Revenue] = 0, BLANK (), [Revenue] - [Budget Revenue] )

Revenue vs Budget % = DIVIDE ( [Revenue vs Budget], [Budget Revenue] )

Operating Profit vs Budget =
IF ( [Budget Revenue] = 0, BLANK (), [Operating Profit] - [Budget Operating Profit] )

-- Conditional-formatting helper: 1 favourable, -1 unfavourable, 0 within threshold
Budget Variance Flag =
VAR _v = [Revenue vs Budget %]
RETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v > 0.05, 1, _v < -0.05, -1, 0 )
```

## 4. Cash and balances (semi-additive)

```DAX
-- Running cash from the direct-method ledger + opening balance per entity
Cash Balance =
VAR _end = MAX ( dim_date[date] )
VAR _opening = SUMX ( VALUES ( dim_entity[entity_id] ),
                 SWITCH ( dim_entity[entity_id], "AR", 85000, "BB", 120000 ) )
RETURN
    _opening + CALCULATE ( SUM ( fact_cash[amount] ), dim_date[date] <= _end, ALL ( dim_date ) )

Net Cash Flow = SUM ( fact_cash[amount] )

-- Month-end snapshot measures from balances_monthly (do not sum across months)
Receivables =
CALCULATE (
    SUM ( balances_monthly[accounts_receivable] ) + SUM ( balances_monthly[platform_receivable] ),
    LASTNONBLANK ( dim_date[month], CALCULATE ( COUNTROWS ( balances_monthly ) ) )
)

Inventory =
CALCULATE ( SUM ( balances_monthly[inventory] ),
    LASTNONBLANK ( dim_date[month], CALCULATE ( COUNTROWS ( balances_monthly ) ) ) )

Cash vs Profit Gap = [Operating Profit] - [Net Cash Flow]
```

## 5. Appliance repair operations

```DAX
Jobs = COUNTROWS ( fact_job )

Warranty Callbacks = CALCULATE ( [Jobs], fact_job[job_type] = "Warranty Callback" )

Paid Jobs = [Jobs] - [Warranty Callbacks]

Job Revenue = SUM ( fact_job[revenue] )

Average Ticket = DIVIDE ( [Job Revenue], [Paid Jobs] )

Technician Payouts = SUM ( fact_job[commission] )

Parts Cost = SUM ( fact_job[parts_cost] )

Job Gross Profit = SUM ( fact_job[gross_profit] )

Gross Profit per Job = DIVIDE ( [Job Gross Profit], [Jobs] )

Technician Margin % = DIVIDE ( [Job Gross Profit], [Job Revenue] )

Callback Rate % = DIVIDE ( [Warranty Callbacks], [Jobs] )

Loss-making Jobs =
CALCULATE ( [Jobs], fact_job[profitability_flag] IN { "Loss-making", "Callback (cost only)" } )

Parts % of Revenue = DIVIDE ( [Parts Cost], [Job Revenue] )

Location Operating Profit = SUM ( fact_location_monthly[location_operating_profit] )

Location Operating Margin % =
DIVIDE ( [Location Operating Profit], SUM ( fact_location_monthly[net_revenue] ) )
```

## 6. Receivables and payments

```DAX
AR Balance = SUM ( fact_ar_invoice[ar_balance] )      -- as-of snapshot (30 Nov 2026)

AR 90+ Days = CALCULATE ( [AR Balance], fact_ar_invoice[aging_bucket] = "90+" )

Invoices Unpaid = CALCULATE ( COUNTROWS ( fact_ar_invoice ), fact_ar_invoice[payment_status] = "Unpaid" )

Write-offs = SUM ( fact_ar_invoice[write_off_amount] )

Receipts =
CALCULATE ( SUM ( fact_payment[gross_amount] ), fact_payment[txn_type] = "Payment",
    fact_payment[match_status] <> "Duplicate export row - excluded" )

Auto-match Rate % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_payment ), LEFT ( fact_payment[match_status], 7 ) = "Matched" ),
    CALCULATE ( COUNTROWS ( fact_payment ), fact_payment[txn_type] = "Payment",
        fact_payment[match_status] <> "Duplicate export row - excluded" )
)

Unmatched Receipts = CALCULATE ( COUNTROWS ( fact_payment ), fact_payment[match_status] = "Unmatched" )

Duplicate Export Rows =
CALCULATE ( COUNTROWS ( fact_payment ), fact_payment[match_status] = "Duplicate export row - excluded" )
```

## 7. Beauty brand: products and creators

```DAX
Product Net Revenue = SUM ( fact_product_monthly[net_revenue] )

Product Contribution = SUM ( fact_product_monthly[contribution_profit] )

Contribution Margin % = DIVIDE ( [Product Contribution], [Product Net Revenue] )

Refund Rate % =
DIVIDE (
    - SUM ( fact_product_monthly[refunds] ),
    SUM ( fact_product_monthly[gross_sales] ) + SUM ( fact_product_monthly[discounts] )
)

Creator Cost = SUM ( fact_creator_monthly[creator_cost] )

Attributed Revenue = SUM ( fact_creator_monthly[attributed_net_revenue] )

Attributed Gross Profit = SUM ( fact_creator_monthly[attributed_gross_profit] )

Videos Published = SUM ( fact_creator_monthly[videos_published] )

Cost per Video = DIVIDE ( [Creator Cost], [Videos Published] )

ROAS = DIVIDE ( [Attributed Revenue], [Creator Cost] )

Creator ROI % = DIVIDE ( [Attributed Gross Profit] - [Creator Cost], [Creator Cost] )

Revenue per Creator =
DIVIDE ( [Attributed Revenue], DISTINCTCOUNT ( fact_creator_monthly[creator_id] ) )
```

## 8. Exceptions

```DAX
Open Exceptions = CALCULATE ( COUNTROWS ( exception_log ), exception_log[status] = "Open" )

High Severity Exceptions = CALCULATE ( [Open Exceptions], exception_log[severity] = "High" )

Money at Risk = CALCULATE ( SUM ( exception_log[amount] ), exception_log[status] = "Open" )

Duplicate Payment Alerts =
CALCULATE ( [Open Exceptions],
    exception_log[exception_type] IN { "Duplicate customer payment / overpayment", "Duplicate supplier payment",
        "Duplicate creator invoice", "Duplicate subscription charge", "Possible duplicate vendor charge" } )
```

## 9. Formatting helpers

```DAX
-- Use as field value for font colour on KPI cards
Margin Colour =
IF ( [Operating Margin %] < 0.12, "#dc3c3d", "#0aac23" )

-- Title that follows slicers
Report Title =
"Executive Finance Overview - " & SELECTEDVALUE ( dim_entity[entity_name], "All entities" )
    & " - " & FORMAT ( MAX ( dim_date[date] ), "mmm yyyy" )
```
