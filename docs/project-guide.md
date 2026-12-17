# Project guide

How to run the project, find your way around it, and use each output.

## 1. Run it

Requires Python 3.10+ (tested on 3.13).

```bash
pip install -r requirements.txt
python python/run_pipeline.py            # regenerate data and rebuild everything (about 2-3 min)
python python/run_pipeline.py --skip-generate   # keep data/raw, rebuild the rest
python -m pytest -q tests                # 59 tests
```

The workbooks in `excel/` are committed already calculated. `build_excel.py` writes formulas
with openpyxl and then, if LibreOffice and the recalculation helper are available, fills in the
cached values so previews show numbers. Without LibreOffice the formulas are still there and
Excel calculates them on open.

## 2. Folder map

| Folder | Contents |
|---|---|
| `data/raw/` | Synthetic source exports, by business, plus `shared/scenario_manifest.json` |
| `data/reference/` | Chart of accounts, expense rules, budget assumptions |
| `data/processed/` | Staging, reconciliation, GL, cash, balances and KPI tables |
| `python/` | Pipeline scripts (see `run_pipeline.py` for the order) |
| `sql/` | DuckDB data model, KPI views, 15 validation checks |
| `excel/` | Three workbooks and optional VBA |
| `google-sheets/` | CSV templates, setup guide, Apps Script |
| `power-bi/` | Model, DAX, Power Query M, theme and report spec (no PBIX) |
| `dashboards/` | Dashboard images |
| `case-studies/` | The two business write-ups |
| `docs/` | Architecture, KPI definitions, scenarios, automation, coverage matrix, portfolio review |
| `tests/` | pytest suite |

## 3. Using the Excel workbooks

**Finance_KPI_Dashboard.xlsx**

* `Dashboard`: choose an entity (All, Appliance Repair, Beauty Brand) in B4 and a month in B5.
  Change the target margin in B6. Tiles, the P&L vs prior month and budget, the 12-month charts
  and the exception summary all update.
* `Technicians`: choose a start and end month; technician and location tables update.
* `Creators & Products`: creator ROI and product contribution for the chosen range.
* `Exceptions`: the full exception log as a filterable table.
* `Definitions`: every KPI formula in words.

**Weekly_PnL_Report.xlsx**: choose an entity and week on `Weekly P&L`. `13-Week Trend`,
`Technician Weekly`, `Technician Page` (pick a technician in B4), `Weekly Cash Flow`, `Monthly P&L` and `Budget vs Actual` follow the same pattern.

**Payment_Reconciliation.xlsx**: the November 2026 close pack. Start on `Summary`. The AR
roll-forward and the receipts-by-source proof must show RECONCILED and TIES. The `Payments`
sheet re-matches every payment with Excel formulas next to the engine's result, so the two
methods can be compared row by row.

### Adding a PivotTable (manual step)

openpyxl cannot create PivotTables, so the summaries use SUMIFS. To add one in Excel: click
inside a `Data_*` table, Insert > PivotTable > New worksheet, then for example rows = `month`,
columns = `entity_id`, values = Sum of `operating_profit`. Add a slicer on `entity_id` with
PivotTable Analyze > Insert Slicer.

### Replacing Data_* sheets with Power Query

1. Data > Get Data > Launch Power Query Editor.
2. Home > New Source > Blank Query > Advanced Editor, paste `power-bi/power-query/00_DataFolder_parameter.pq`
   and set the folder to your copy of `data/processed/`.
3. Add `01_fnLoadCsv.pq`, then the table queries from `03_other_tables.pq`.
4. Close & Load To > existing `Data_*` table location. The `RefreshAll` macro in
   `excel/vba/FinanceDashboardTools.bas` then refreshes and recalculates in one step.

## 4. Google Sheets

See [`google-sheets/setup-guide.md`](../google-sheets/setup-guide.md): import the templates as
tabs, then add the formulas listed there. The Apps Script matcher is optional and untested.

## 5. Power BI

See [`power-bi/data-model.md`](../power-bi/data-model.md) for build steps, relationships and the
validation totals the finished report must show, then
[`report-spec.md`](../power-bi/report-spec.md) for the pages. The PBIX file itself is not in the
repository.

## 6. Changing the scenario

All business assumptions sit at the top of `python/generate_data.py` (technicians, prices,
customer behaviour, creators, planted events). Change them, re-run the full pipeline, then run
the tests. Tests that assert specific planted findings will tell you which findings your change
affected.

## 7. Using your own data

Replace the files in `data/raw/` with real exports in the same column layout (see the headers
of each file), keep the `data/reference/` files in step with your chart of accounts, and run
with `--skip-generate`. Real exports usually need small changes to the parsers in
`data_processing.py`.
