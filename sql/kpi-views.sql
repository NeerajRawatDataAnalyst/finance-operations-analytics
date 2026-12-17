-- =============================================================================
-- KPI and reporting views. Each view re-derives a number the Python pipeline,
-- Excel workbooks and Power BI measures also produce; tests/test_consistency.py
-- asserts they agree. Definitions: docs/financial-kpis.md
-- =============================================================================

-- P&L by entity, month and account (accrual basis)
CREATE OR REPLACE VIEW v_pnl_monthly AS
SELECT g.entity_id, DATE_TRUNC('month', g.posting_date) AS month, g.account_code, a.account_name, a.pnl_section, a.pnl_group,
       ROUND(SUM(g.amount), 2) AS amount
FROM fact_gl g JOIN dim_account a USING (account_code)
GROUP BY ALL;

-- Headline KPIs. Costs are shown as positive numbers.
CREATE OR REPLACE VIEW v_kpi_monthly AS
WITH s AS (
  SELECT entity_id, month,
         SUM(CASE WHEN pnl_section = 'Revenue' THEN amount END)             AS revenue,
         -SUM(CASE WHEN pnl_section = 'Direct Costs' THEN amount END)       AS direct_costs,
         -SUM(CASE WHEN pnl_section = 'Operating Expenses' THEN amount END) AS operating_expenses
  FROM v_pnl_monthly GROUP BY ALL)
SELECT entity_id, month, ROUND(revenue, 2) AS revenue, ROUND(direct_costs, 2) AS direct_costs,
       ROUND(revenue - direct_costs, 2) AS gross_profit, ROUND(operating_expenses, 2) AS operating_expenses,
       ROUND(revenue - direct_costs - operating_expenses, 2) AS operating_profit,
       ROUND((revenue - direct_costs) / NULLIF(revenue, 0), 4) AS gross_margin_pct,
       ROUND((revenue - direct_costs - operating_expenses) / NULLIF(revenue, 0), 4) AS operating_margin_pct
FROM s;

-- Weekly P&L: variable costs on posting date; fixed monthly costs (dim_account.prorate_weekly = 1)
-- spread evenly across the days of the month so weeks are comparable.
CREATE OR REPLACE VIEW v_pnl_weekly AS
WITH fixed AS (
  SELECT g.entity_id, DATE_TRUNC('month', g.posting_date) AS month, g.account_code, SUM(g.amount) AS amount
  FROM fact_gl g JOIN dim_account a USING (account_code) WHERE a.prorate_weekly = '1' GROUP BY ALL),
spread AS (
  SELECT f.entity_id, CAST(d.date AS DATE) AS date, f.account_code,
         f.amount / DAY(LAST_DAY(f.month)) AS amount
  FROM fixed f JOIN dim_date d ON DATE_TRUNC('month', CAST(d.date AS DATE)) = f.month),
variable AS (
  SELECT g.entity_id, g.posting_date AS date, g.account_code, g.amount
  FROM fact_gl g JOIN dim_account a USING (account_code) WHERE a.prorate_weekly = '0')
SELECT entity_id, DATE_TRUNC('week', date) AS week_start, account_code, ROUND(SUM(amount), 2) AS amount
FROM (SELECT * FROM spread UNION ALL SELECT * FROM variable) GROUP BY ALL;

-- Budget vs actual by section
CREATE OR REPLACE VIEW v_budget_vs_actual AS
WITH a AS (SELECT entity_id, month, pnl_section, SUM(amount) AS actual FROM v_pnl_monthly GROUP BY ALL),
     b AS (SELECT b.entity_id, b.month, d.pnl_section, SUM(b.budget_amount) AS budget
           FROM fact_budget b JOIN dim_account d USING (account_code) GROUP BY ALL)
SELECT b.entity_id, b.month, b.pnl_section, ROUND(COALESCE(a.actual, 0), 2) AS actual, ROUND(b.budget, 2) AS budget,
       ROUND(COALESCE(a.actual, 0) - b.budget, 2) AS variance,
       ROUND((COALESCE(a.actual, 0) - b.budget) / NULLIF(ABS(b.budget), 0), 4) AS variance_pct
FROM b LEFT JOIN a USING (entity_id, month, pnl_section);

-- Direct-method cash flow and month-end cash
CREATE OR REPLACE VIEW v_cash_flow_monthly AS
SELECT entity_id, DATE_TRUNC('month', cash_date) AS month, cash_category, ROUND(SUM(amount), 2) AS amount
FROM fact_cash GROUP BY ALL;

-- Receivables aging as of 2026-11-30 (appliance repair)
CREATE OR REPLACE VIEW v_ar_aging AS
SELECT aging_bucket, customer_type, COUNT(*) AS invoices, ROUND(SUM(ar_balance), 2) AS balance
FROM fact_ar_invoice WHERE ar_balance > 0.01 GROUP BY ALL ORDER BY aging_bucket;

-- Technician scorecard (job-level gross profit = revenue - parts - commission)
CREATE OR REPLACE VIEW v_technician_scorecard AS
SELECT j.tech_id, t.tech_name, j.location_id, COUNT(*) AS jobs,
       SUM(CASE WHEN job_type = 'Warranty Callback' THEN 1 ELSE 0 END) AS callbacks,
       ROUND(SUM(revenue), 2) AS revenue, ROUND(SUM(parts_cost), 2) AS parts_cost, ROUND(SUM(commission), 2) AS commission,
       ROUND(SUM(gross_profit), 2) AS gross_profit,
       ROUND(SUM(revenue) / NULLIF(SUM(CASE WHEN job_type <> 'Warranty Callback' THEN 1 ELSE 0 END), 0), 2) AS avg_ticket,
       ROUND(SUM(gross_profit) / COUNT(*), 2) AS gross_profit_per_job,
       ROUND(SUM(gross_profit) / NULLIF(SUM(revenue), 0), 4) AS gross_margin_pct
FROM fact_job j JOIN dim_technician t USING (tech_id) GROUP BY ALL;

-- Creator ROI (attributed revenue uses the discount-code attribution rule in docs/financial-kpis.md)
CREATE OR REPLACE VIEW v_creator_roi AS
WITH cost AS (SELECT creator_id, -SUM(amount) AS creator_cost FROM fact_gl
              WHERE entity_id = 'BB' AND account_code = '6060' AND creator_id <> '' GROUP BY ALL),
rev AS (SELECT creator_id, SUM(amount) AS attributed_net_revenue FROM fact_gl
        WHERE entity_id = 'BB' AND creator_id <> '' AND account_code IN ('4100', '4110', '4190', '4195') GROUP BY ALL),
dc AS (SELECT creator_id, SUM(amount) AS attributed_direct_costs FROM fact_gl
       WHERE entity_id = 'BB' AND creator_id <> '' AND account_code IN ('5100', '5110', '5120') GROUP BY ALL),
vid AS (SELECT creator_id, COUNT(*) AS videos_published, SUM(views) AS views FROM fact_content WHERE status = 'Published' GROUP BY ALL)
SELECT c.creator_id, c.handle, c.platform, c.tier, COALESCE(v.videos_published, 0) AS videos_published, COALESCE(v.views, 0) AS views,
       ROUND(COALESCE(cost.creator_cost, 0), 2) AS creator_cost, ROUND(COALESCE(rev.attributed_net_revenue, 0), 2) AS attributed_net_revenue,
       ROUND(COALESCE(rev.attributed_net_revenue, 0) + COALESCE(dc.attributed_direct_costs, 0), 2) AS attributed_gross_profit,
       ROUND((COALESCE(rev.attributed_net_revenue, 0) + COALESCE(dc.attributed_direct_costs, 0) - COALESCE(cost.creator_cost, 0))
             / NULLIF(cost.creator_cost, 0), 4) AS creator_roi
FROM dim_creator c LEFT JOIN cost USING (creator_id) LEFT JOIN rev USING (creator_id) LEFT JOIN dc USING (creator_id) LEFT JOIN vid v USING (creator_id);

-- Product P&L (direct lines only; order-level costs are allocated in python/build_financials.py)
CREATE OR REPLACE VIEW v_product_direct_pnl AS
SELECT product_sku,
       ROUND(SUM(CASE WHEN account_code IN ('4100', '4190', '4195') THEN amount ELSE 0 END), 2) AS net_product_revenue,
       ROUND(-SUM(CASE WHEN account_code = '5100' THEN amount ELSE 0 END), 2) AS cogs,
       ROUND(-SUM(CASE WHEN account_code = '4195' THEN amount ELSE 0 END)
             / NULLIF(SUM(CASE WHEN account_code IN ('4100', '4190') THEN amount ELSE 0 END), 0), 4) AS refund_rate_pct
FROM fact_gl WHERE entity_id = 'BB' AND product_sku <> '' GROUP BY ALL;
