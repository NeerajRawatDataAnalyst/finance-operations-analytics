-- =============================================================================
-- Financial validation checks. Every row should return status = 'PASS'.
-- python/run_sql.py runs this file and fails the build on any FAIL.
-- =============================================================================
CREATE OR REPLACE VIEW v_validation AS

-- 1. Invoice arithmetic: total = fee + labor + parts - discount + tax
SELECT '01 Invoice arithmetic ties' AS check_name,
       COUNT(*) FILTER (WHERE ABS(service_fee + labor_amount + parts_amount - discount_amount + sales_tax - invoice_total) > 0.01) AS failing_rows,
       'invoices whose components do not add to the total' AS detail
FROM fact_ar_invoice

UNION ALL -- 2. Applied payments never exceed invoice total, open balance = total - applied
SELECT '02 Invoice applied + open = total',
       COUNT(*) FILTER (WHERE invoice_status = 'Issued' AND (ABS(invoice_total - applied - open_balance) > 0.01 OR applied - invoice_total > 0.01)),
       'issued invoices where applied + open balance <> total'
FROM fact_ar_invoice

UNION ALL -- 3. No duplicate invoice numbers
SELECT '03 Invoice numbers unique', COUNT(*) - COUNT(DISTINCT invoice_number), 'duplicate invoice numbers' FROM fact_ar_invoice

UNION ALL -- 4. AR service revenue in the GL equals invoiced revenue (ex tax) on live invoices
SELECT '04 GL service revenue = invoiced revenue',
       CASE WHEN ABS((SELECT SUM(amount) FROM fact_gl WHERE entity_id = 'AR' AND account_code IN ('4000', '4010', '4020', '4090'))
                   - (SELECT SUM(revenue_ex_tax) FROM fact_ar_invoice WHERE invoice_status = 'Issued')) < 1 THEN 0 ELSE 1 END,
       'sum of 4000-4090 vs sum of invoice revenue ex tax'

UNION ALL -- 5. Payment allocation: applied + unapplied = gross for every matched payment
SELECT '05 Payment allocation ties',
       COUNT(*) FILTER (WHERE match_status LIKE 'Matched%' AND ABS(applied_amount + unapplied_amount - gross_amount) > 0.01),
       'matched payments where applied + unapplied <> gross'
FROM fact_ar_payment

UNION ALL -- 6. Duplicate export rows are excluded from cash
SELECT '06 Duplicate export rows excluded from cash',
       CASE WHEN ABS((SELECT SUM(amount) FROM fact_cash WHERE entity_id = 'AR' AND cash_category = 'Customer receipts')
                   - (SELECT SUM(CASE WHEN source <> 'Cash' THEN gross_amount
                                      WHEN CAST(deposit_date AS DATE) <= DATE '2026-11-30' THEN amount_deposited ELSE 0 END) FROM fact_ar_payment
                      WHERE txn_type = 'Payment' AND match_status <> 'Duplicate export row - excluded')) < 0.5 THEN 0 ELSE 1 END,
       'customer receipts in cash flow vs de-duplicated payments'

UNION ALL -- 7. Receivables aging total = month-end AR balance
SELECT '07 AR aging = balance sheet AR',
       CASE WHEN ABS((SELECT SUM(ar_balance) FROM fact_ar_invoice WHERE ar_balance > 0)
                   - (SELECT accounts_receivable FROM balances_monthly WHERE entity_id = 'AR' ORDER BY month_end DESC LIMIT 1)) < 1 THEN 0 ELSE 1 END,
       'sum of open invoice balances vs month-end receivable'

UNION ALL -- 8. Balance sheet proof: assets - liabilities = opening equity + cumulative profit +/- owner flows
SELECT '08 Balance sheet proof (every month)', COUNT(*) FILTER (WHERE ABS(balance_check_difference) > 1), 'months out of balance by more than $1'
FROM balances_monthly

UNION ALL -- 9. Every GL account exists in the chart of accounts
SELECT '09 GL accounts mapped', COUNT(*) FILTER (WHERE a.account_code IS NULL), 'GL rows with unknown account'
FROM fact_gl g LEFT JOIN dim_account a USING (account_code)

UNION ALL -- 10. Weekly P&L (with pro-ration) sums to the same total as the monthly P&L
SELECT '10 Weekly P&L = monthly P&L',
       CASE WHEN ABS((SELECT SUM(amount) FROM v_pnl_weekly) - (SELECT SUM(amount) FROM v_pnl_monthly)) < 1 THEN 0 ELSE 1 END,
       'total of weekly view vs monthly view'

UNION ALL -- 11. Beauty brand product sales in GL = order lines
SELECT '11 GL product sales = order lines',
       CASE WHEN ABS((SELECT SUM(amount) FROM fact_gl WHERE entity_id = 'BB' AND account_code = '4100')
                   - (SELECT SUM(line_gross) FROM fact_order_line)) < 1 THEN 0 ELSE 1 END,
       'account 4100 vs sum of line_gross'

UNION ALL -- 12. Order arithmetic: total = subtotal - discount + shipping + tax
SELECT '12 Order arithmetic ties', COUNT(*) FILTER (WHERE ABS(subtotal - discount + shipping + tax - total) > 0.01), 'orders that do not add up'
FROM fact_order

UNION ALL -- 13. Creator invoice audit: approved + variance = invoice amount
SELECT '13 Creator invoice audit ties', COUNT(*) FILTER (WHERE ABS(approved_amount + variance - invoice_amount) > 0.01), 'creator invoices'
FROM fact_creator_invoice

UNION ALL -- 14. Cash roll-forward: opening cash + all movements = month-end cash
SELECT '14 Cash roll-forward',
       COUNT(*) FILTER (WHERE ABS(b.cash - (o.opening_cash + COALESCE(c.moves, 0))) > 0.5),
       'entity month-ends where cash does not roll forward'
FROM balances_monthly b
JOIN (SELECT 'AR' AS entity_id, 85000.0 AS opening_cash UNION ALL SELECT 'BB', 120000.0) o USING (entity_id)
LEFT JOIN LATERAL (SELECT SUM(amount) AS moves FROM fact_cash c WHERE c.entity_id = b.entity_id AND c.cash_date <= CAST(b.month_end AS DATE)) c ON TRUE

UNION ALL -- 15. Job profitability reconciles to the GL gross profit lines for appliance repair
SELECT '15 Job-level gross profit = GL',
       CASE WHEN ABS((SELECT SUM(gross_profit) FROM fact_job)
                   - (SELECT SUM(amount) FROM fact_gl WHERE entity_id = 'AR' AND account_code IN ('4000', '4010', '4020', '4090', '5010')
                      OR (entity_id = 'AR' AND account_code = '5000' AND source = 'Housecall Pro'))) < 1 THEN 0 ELSE 1 END,
       'sum of job gross profit vs GL revenue - parts - commission';

SELECT check_name, failing_rows, CASE WHEN failing_rows = 0 THEN 'PASS' ELSE 'FAIL' END AS status, detail
FROM v_validation ORDER BY check_name;
