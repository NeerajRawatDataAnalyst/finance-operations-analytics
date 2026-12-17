# Power BI data model

> **PBIX status: incomplete.** The build environment for this repository cannot run Power BI
> Desktop, so no `.pbix` is included (an empty or untested file would be worse than none).
> This page, [`dax-measures.md`](dax-measures.md), [`report-spec.md`](report-spec.md), the
> Power Query scripts in [`power-query/`](power-query/) and the theme file are everything needed
> to build it in about half a day. The data and every KPI it should show are produced and tested
> by the Python/SQL pipeline.

## Star schema

```mermaid
erDiagram
    dim_date ||--o{ fact_gl : posting_date
    dim_date ||--o{ fact_cash : cash_date
    dim_date ||--o{ fact_budget : month
    dim_date ||--o{ fact_job : invoice_date
    dim_entity ||--o{ fact_gl : entity_id
    dim_entity ||--o{ fact_cash : entity_id
    dim_entity ||--o{ fact_budget : entity_id
    dim_account ||--o{ fact_gl : account_code
    dim_account ||--o{ fact_budget : account_code
    dim_location ||--o{ fact_gl : location_id
    dim_location ||--o{ fact_job : location_id
    dim_technician ||--o{ fact_gl : tech_id
    dim_technician ||--o{ fact_job : tech_id
    dim_product ||--o{ fact_gl : product_sku
    dim_product ||--o{ fact_product_monthly : product_sku
    dim_creator ||--o{ fact_gl : creator_id
    dim_creator ||--o{ fact_creator_monthly : creator_id
```

| Table | Grain | Source file | Notes |
|---|---|---|---|
| `fact_gl` | one P&L posting | `fact_gl.csv` (666k rows) | accrual basis; signed amount; optional keys for location, technician, product, creator, channel |
| `fact_pnl_weekly` | entity x week x account | `pnl_weekly.csv` | fixed monthly costs pro-rated by day; used by the weekly page |
| `fact_cash` | one cash movement | `fact_cash.csv` | direct method; includes owner distributions and sales tax remitted |
| `fact_budget` | entity x month x account | `fact_budget.csv` | FY2025-FY2026 |
| `balances_monthly` | entity x month end | `balances_monthly.csv` | snapshot: use `LASTNONBLANK`, never sum across months |
| `fact_job` | one appliance-repair job | `job_profitability.csv` | revenue, parts, commission, gross profit, flag |
| `fact_ar_invoice` | one invoice | `recon_ar_invoice_status.csv` | as-of 30 Nov 2026 balances and aging |
| `fact_payment` | one standardized payment | `recon_ar_payment_matches.csv` | source, fee, match rule, applied / unapplied |
| `fact_location_monthly` | location x month | `location_monthly.csv` | location P&L with documented allocations |
| `fact_product_monthly` | product x month | `product_monthly.csv` | product P&L and contribution |
| `fact_creator_monthly` | creator x month | `creator_monthly.csv` | content, cost, attributed revenue and profit |
| `exception_log` | one exception | `exception_log.csv` | reconciliation findings, both businesses |

Relationships are single-direction, one-to-many from dimensions to facts. `dim_date[date]`
relates to the date column of each fact; for monthly facts (`fact_budget`, `*_monthly`) relate
`dim_date[date]` to the month-start date. Mark `dim_date` as the date table.

Blank keys in `fact_gl` (for example, a rent posting has no technician) are converted to null in
Power Query so they appear as "(Blank)" rather than breaking relationships.

## Row-level security

One role per business so a manager of one company sees only their entity:

```DAX
-- Role "Appliance repair": table dim_entity
[entity_id] = "AR"
-- Role "Beauty brand": table dim_entity
[entity_id] = "BB"
```

For a fractional CFO serving both, no role (or an "All" role) is assigned.

## Refresh

* **Local / portfolio:** run `python python/run_pipeline.py`, then *Refresh* in Power BI Desktop
  (the `DataFolder` parameter points at `data/processed/`).
* **Production design (not implemented here):** land source exports in SharePoint or OneLake,
  run the pipeline on a schedule (Azure Function / Fabric notebook), and use scheduled refresh on
  the semantic model. See `docs/automation.md`.

## Build steps

1. Create parameter `DataFolder` (`power-query/00_DataFolder_parameter.pq`).
2. Create function `fnLoadCsv` (`power-query/01_fnLoadCsv.pq`).
3. Create one query per table from `02_fact_gl.pq` and `03_other_tables.pq`.
4. Build relationships as in the diagram; mark `dim_date` as date table; hide key columns.
5. Create a `_Measures` table and paste the measures from `dax-measures.md`.
6. Import `finance-operations-theme.json` (View > Themes > Browse for themes).
7. Build pages per `report-spec.md`.
8. Validate: Nov 2026, all entities should show revenue $519,237, operating profit $90,841 and
   cash $853,329 (the same values as `excel/Finance_KPI_Dashboard.xlsx`).
