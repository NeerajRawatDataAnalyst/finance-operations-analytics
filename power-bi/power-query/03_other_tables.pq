// One query per table. Copy each block into its own blank query named as in the comment.

// dim_date
fnLoadCsv("dim_date.csv", {{"date", type date}, {"year", Int64.Type}, {"month", type date}, {"week_start", type date}, {"is_month_end", type logical}})

// dim_account
fnLoadCsv("dim_account.csv", {{"account_code", type text}, {"sort_order", Int64.Type}, {"sign", Int64.Type}, {"prorate_weekly", Int64.Type}})

// dim_entity, dim_location, dim_technician, dim_product, dim_creator, dim_supplier
fnLoadCsv("dim_entity.csv", {})
fnLoadCsv("dim_location.csv", {{"monthly_rent", Currency.Type}, {"open_date", type date}})
fnLoadCsv("dim_technician.csv", {{"hire_date", type date}, {"term_date", type date}, {"commission_pct", type number}})
fnLoadCsv("dim_product.csv", {{"list_price", Currency.Type}, {"unit_cogs", Currency.Type}, {"launch_date", type date}})
fnLoadCsv("dim_creator.csv", {{"followers", Int64.Type}, {"fee_per_video", Currency.Type}, {"commission_pct", type number}, {"videos_per_month", Int64.Type}})

// fact_cash
fnLoadCsv("fact_cash.csv", {{"cash_date", type date}, {"amount", Currency.Type}})

// fact_budget
fnLoadCsv("fact_budget.csv", {{"month", type date}, {"account_code", type text}, {"budget_amount", Currency.Type}})

// balances_monthly (month-end snapshot: use LASTNONBLANK / semi-additive measures)
fnLoadCsv("balances_monthly.csv", {{"month", type date}, {"month_end", type date}, {"cash", Currency.Type}, {"accounts_receivable", Currency.Type},
    {"platform_receivable", Currency.Type}, {"inventory", Currency.Type}, {"payables", Currency.Type}})

// fact_job (job_profitability.csv)
fnLoadCsv("job_profitability.csv", {{"invoice_date", type date}, {"month", type date}, {"revenue", Currency.Type}, {"parts_cost", Currency.Type},
    {"commission", Currency.Type}, {"gross_profit", Currency.Type}, {"gross_margin_pct", type number}})

// fact_ar_invoice (recon_ar_invoice_status.csv)
fnLoadCsv("recon_ar_invoice_status.csv", {{"invoice_date", type date}, {"invoice_total", Currency.Type}, {"applied", Currency.Type},
    {"open_balance", Currency.Type}, {"ar_balance", Currency.Type}, {"write_off_amount", Currency.Type}, {"days_outstanding", Int64.Type}})

// fact_payment (recon_ar_payment_matches.csv)
fnLoadCsv("recon_ar_payment_matches.csv", {{"txn_date", type date}, {"gross_amount", Currency.Type}, {"fee", Currency.Type},
    {"applied_amount", Currency.Type}, {"unapplied_amount", Currency.Type}})

// fact_creator_monthly, fact_product_monthly, fact_location_monthly, fact_technician_monthly
fnLoadCsv("creator_monthly.csv", {{"month", type date}, {"views", Int64.Type}, {"creator_cost", Currency.Type}, {"attributed_net_revenue", Currency.Type}, {"attributed_gross_profit", Currency.Type}})
fnLoadCsv("product_monthly.csv", {{"month", type date}, {"units", Int64.Type}, {"net_revenue", Currency.Type}, {"gross_profit", Currency.Type}, {"creator_cost", Currency.Type}, {"contribution_profit", Currency.Type}})
fnLoadCsv("location_monthly.csv", {{"month", type date}, {"net_revenue", Currency.Type}, {"gross_profit", Currency.Type}, {"location_operating_profit", Currency.Type}})

// exception_log
fnLoadCsv("exception_log.csv", {{"txn_date", type date}, {"amount", Currency.Type}})
