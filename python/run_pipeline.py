"""
Run the whole pipeline end to end:

  1. generate_data.py      synthetic source exports        -> data/raw/
  2. data_processing.py    standardize + categorize         -> data/processed/stg_*, dim_*
  3. reconciliation.py     matching, audits, exception log  -> data/processed/recon_*, exception_log
  4. build_financials.py   GL, cash, balances, KPIs, budget -> data/processed/fact_*, *_monthly
  5. run_sql.py            DuckDB model + validation checks -> data/finance.duckdb
  6. build_excel.py        Excel workbooks                  -> excel/
  7. build_sheets_templates.py  Google Sheets CSV templates -> google-sheets/templates/
  8. render_dashboards.py  dashboard images                 -> dashboards/

Usage:  python python/run_pipeline.py            (all steps)
        python python/run_pipeline.py --skip-generate
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["generate_data.py", "data_processing.py", "reconciliation.py", "build_financials.py", "run_sql.py",
         "build_excel.py", "build_sheets_templates.py", "render_dashboards.py"]

if __name__ == "__main__":
    steps = STEPS[1:] if "--skip-generate" in sys.argv else STEPS
    for s in steps:
        if not (HERE / s).exists():
            print(f"-- skipping {s} (not present)")
            continue
        print(f"\n=== {s}")
        r = subprocess.run([sys.executable, str(HERE / s)])
        if r.returncode:
            sys.exit(f"step {s} failed")
    print("\nPipeline complete.")
