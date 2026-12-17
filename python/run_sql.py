"""
Step 4 of the pipeline: build the DuckDB warehouse from data/processed, create the
KPI views and run sql/financial-validation.sql. Exits non-zero if any check fails.

Run:  python python/run_sql.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "finance.duckdb"


def connect() -> duckdb.DuckDBPyConnection:
    import os
    os.chdir(ROOT)
    con = duckdb.connect(str(DB))
    for f in ("data-model.sql", "kpi-views.sql"):
        con.execute((ROOT / "sql" / f).read_text())
    return con


def main() -> int:
    con = connect()
    sql = (ROOT / "sql" / "financial-validation.sql").read_text()
    df = con.execute(sql).df()          # DuckDB runs the script and returns the last result
    print(df.to_string(index=False))
    (ROOT / "data" / "processed" / "sql_validation_results.csv").write_text(df.to_csv(index=False))
    failed = (df.status != "PASS").sum()
    print(f"\n{len(df) - failed}/{len(df)} SQL validation checks passed")
    con.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
