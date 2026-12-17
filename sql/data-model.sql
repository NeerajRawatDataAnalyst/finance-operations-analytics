-- =============================================================================
-- Finance & Operations Analytics: star schema (DuckDB dialect)
-- All data is SYNTHETIC. Load order: dimensions -> facts -> views.
--
-- Run from the repository root:  python python/run_sql.py
--   (or)  duckdb finance.duckdb < sql/data-model.sql
--
-- Portability notes (SQL Server / Azure SQL / Fabric Warehouse):
--   * replace read_csv_auto(...) with BULK INSERT / COPY INTO / OPENROWSET
--   * DATE_TRUNC('month', d)  ->  DATEFROMPARTS(YEAR(d), MONTH(d), 1)
--   * DOUBLE -> DECIMAL(18,2) for money columns
-- =============================================================================

-- ---------------------------------------------------------------- dimensions
CREATE OR REPLACE TABLE dim_entity     AS SELECT * FROM read_csv_auto('data/processed/dim_entity.csv', header=true);
CREATE OR REPLACE TABLE dim_account    AS SELECT CAST(account_code AS VARCHAR) AS account_code, account_name, pnl_section,
                                                 pnl_group, sort_order, sign, prorate_weekly, entity_scope
                                          FROM read_csv_auto('data/processed/dim_account.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE dim_date       AS SELECT * FROM read_csv_auto('data/processed/dim_date.csv', header=true);
CREATE OR REPLACE TABLE dim_location   AS SELECT * FROM read_csv_auto('data/processed/dim_location.csv', header=true);
CREATE OR REPLACE TABLE dim_technician AS SELECT * FROM read_csv_auto('data/processed/dim_technician.csv', header=true);
CREATE OR REPLACE TABLE dim_supplier   AS SELECT * FROM read_csv_auto('data/processed/dim_supplier.csv', header=true);
CREATE OR REPLACE TABLE dim_product    AS SELECT * FROM read_csv_auto('data/processed/dim_product.csv', header=true);
CREATE OR REPLACE TABLE dim_creator    AS SELECT * FROM read_csv_auto('data/processed/dim_creator.csv', header=true);

-- ---------------------------------------------------------------- facts
-- General ledger: accrual-basis P&L postings. amount is signed: revenue +, costs -.
CREATE OR REPLACE TABLE fact_gl AS
SELECT gl_id, entity_id, CAST(posting_date AS DATE) AS posting_date, CAST(account_code AS VARCHAR) AS account_code,
       CAST(amount AS DOUBLE) AS amount, source, source_id,
       COALESCE(location_id, '') AS location_id, COALESCE(tech_id, '') AS tech_id, COALESCE(channel, '') AS channel,
       COALESCE(product_sku, '') AS product_sku, COALESCE(creator_id, '') AS creator_id
FROM read_csv_auto('data/processed/fact_gl.csv', header=true, all_varchar=true);

-- Direct-method cash movements (cash basis)
CREATE OR REPLACE TABLE fact_cash AS
SELECT entity_id, CAST(cash_date AS DATE) AS cash_date, cash_category, CAST(amount AS DOUBLE) AS amount, channel
FROM read_csv_auto('data/processed/fact_cash.csv', header=true, all_varchar=true);

CREATE OR REPLACE TABLE fact_budget AS
SELECT entity_id, CAST(month AS DATE) AS month, CAST(account_code AS VARCHAR) AS account_code, CAST(budget_amount AS DOUBLE) AS budget_amount
FROM read_csv_auto('data/processed/fact_budget.csv', header=true, all_varchar=true);

-- Appliance repair: invoices with reconciliation status, payments, job profitability
CREATE OR REPLACE TABLE fact_ar_invoice  AS SELECT * FROM read_csv_auto('data/processed/recon_ar_invoice_status.csv', header=true);
CREATE OR REPLACE TABLE fact_ar_payment  AS SELECT * FROM read_csv_auto('data/processed/recon_ar_payment_matches.csv', header=true);
CREATE OR REPLACE TABLE fact_job         AS SELECT * FROM read_csv_auto('data/processed/job_profitability.csv', header=true);
CREATE OR REPLACE TABLE fact_supplier_invoice AS SELECT * FROM read_csv_auto('data/processed/recon_ar_supplier_invoices.csv', header=true);
CREATE OR REPLACE TABLE fact_tech_payout AS SELECT * FROM read_csv_auto('data/processed/recon_ar_technician_payouts.csv', header=true);

-- Beauty brand: orders, lines, refunds, content, creator invoices, subscriptions
CREATE OR REPLACE TABLE fact_order       AS SELECT * FROM read_csv_auto('data/processed/stg_bb_orders.csv', header=true, types={'attributed_creator_id': 'VARCHAR', 'discount_code': 'VARCHAR'});
CREATE OR REPLACE TABLE fact_order_line  AS SELECT * FROM read_csv_auto('data/processed/stg_bb_order_lines.csv', header=true);
CREATE OR REPLACE TABLE fact_refund      AS SELECT * FROM read_csv_auto('data/processed/stg_bb_refunds.csv', header=true);
CREATE OR REPLACE TABLE fact_content     AS SELECT * FROM read_csv_auto('data/processed/stg_bb_content_log.csv', header=true);
CREATE OR REPLACE TABLE fact_creator_invoice AS SELECT * FROM read_csv_auto('data/processed/recon_bb_creator_invoices.csv', header=true);
CREATE OR REPLACE TABLE fact_subscription AS SELECT * FROM read_csv_auto('data/processed/recon_bb_subscriptions.csv', header=true);

CREATE OR REPLACE TABLE exception_log    AS SELECT * FROM read_csv_auto('data/processed/exception_log.csv', header=true);
CREATE OR REPLACE TABLE balances_monthly AS SELECT * FROM read_csv_auto('data/processed/balances_monthly.csv', header=true);
