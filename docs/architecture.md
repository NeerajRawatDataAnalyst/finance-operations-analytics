# Architecture

The project is a small, file-based analytics stack. It is sized for a business with one or two
finance people: everything runs on a laptop in about two minutes, and every output can be
rebuilt from the raw exports.

```mermaid
flowchart LR
    subgraph Sources["Source exports (synthetic)"]
        A1[Housecall Pro jobs & invoices]
        A2[Square transactions]
        A3[Bank: Zelle credits, card & ACH]
        A4[Venmo statement]
        A5[Cash & check log]
        A6[Supplier invoices & payments]
        A7[Technician payouts]
        B1[Shopify & TikTok Shop orders]
        B2[Payouts & settlements]
        B3[Creator content, invoices, payments]
        B4[3PL invoices, POs, subscriptions]
    end

    subgraph Python["Python pipeline"]
        P1[data_processing.py<br/>standardize, categorize]
        P2[reconciliation.py<br/>match, audit, exceptions]
        P3[build_financials.py<br/>GL, cash, balances, KPIs, budget]
    end

    subgraph Model["Processed model (CSV star schema)"]
        M1[(dim_* tables)]
        M2[(fact_gl, fact_cash, fact_budget)]
        M3[(recon_*, exception_log)]
        M4[(pnl, kpi, job, technician,<br/>location, product, creator)]
    end

    subgraph Validate["Validation"]
        S1[DuckDB: data-model.sql<br/>kpi-views.sql]
        S2[financial-validation.sql<br/>15 checks]
        T1[pytest: 57 tests]
    end

    subgraph Outputs["Reporting"]
        X1[Excel: KPI dashboard,<br/>weekly P&L, reconciliation]
        G1[Google Sheets templates<br/>+ Apps Script]
        PB[Power BI model, DAX,<br/>Power Query, report spec]
        D1[Dashboard previews]
    end

    Sources --> P1 --> P2 --> P3 --> Model
    Model --> S1 --> S2
    Model --> T1
    Model --> X1
    Model --> G1
    Model --> PB
    Model --> D1
```

## Layers

| Layer | Folder | What happens | Why this choice |
|---|---|---|---|
| Raw | `data/raw/` | Files shaped like real exports: `$1,234.00` strings, memo text, duplicate rows, voided invoices | Reconciliation logic is only credible if it handles messy inputs |
| Reference | `data/reference/` | Chart of accounts, expense rules, budget assumptions | Finance can change mappings without touching code |
| Staging | `data/processed/stg_*` | One schema per source type; amounts parsed, dates typed, invoice numbers extracted | Downstream code never parses strings again |
| Reconciliation | `data/processed/recon_*` | Payment-to-invoice matching, supplier, payout, creator, 3PL, payout and subscription audits | Separate from the P&L so the matching can be reviewed on its own |
| Financial model | `fact_gl`, `fact_cash`, `balances_monthly`, marts | Accrual GL, direct cash flow, monthly balance sheet items, KPI marts | One GL feeds every report, so numbers agree everywhere |
| Validation | `sql/`, `tests/` | 15 SQL checks and 57 pytest tests | Catches broken ties before a report is shared |
| Reporting | `excel/`, `google-sheets/`, `power-bi/`, `dashboards/` | Same numbers in each tool | Different users live in different tools |

## Data model

A star schema keyed on `entity_id` and `date`:

* **Facts:** `fact_gl` (one row per posting: entity, date, account, amount, and optional
  location, technician, job, product, creator, customer keys), `fact_cash`, `fact_budget`.
* **Dimensions:** `dim_date` (day, ISO week starting Monday, month, quarter, year), `dim_entity`,
  `dim_account` (P&L section, group, sort order, weekly proration flag), `dim_location`,
  `dim_technician`, `dim_supplier`, `dim_customer`, `dim_product`, `dim_creator`.
* **Marts:** pre-aggregated monthly and weekly tables for Excel and Sheets, which cannot hold
  666k GL rows comfortably.

The Power BI version of the model, with relationships and RLS, is in `power-bi/data-model.md`.

## Design decisions

* **CSV and DuckDB, not a warehouse.** The volumes (under 1M rows) do not justify a cloud
  warehouse. DuckDB reads the CSVs directly and runs the same SQL a warehouse would.
* **Pre-built Excel data sheets, not live queries.** The workbooks hold their data in `Data_*`
  tables so they open anywhere, including LibreOffice and Excel for the web. The Power Query M
  code in `power-bi/power-query/` can replace those sheets when a shared folder exists.
* **Rules as reference data.** Expense categorization and budget growth live in CSVs.
* **Deterministic generation.** The generator uses a fixed seed, so every run produces the same
  numbers and the tests can assert exact findings.
