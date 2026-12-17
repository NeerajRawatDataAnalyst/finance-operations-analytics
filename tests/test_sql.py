"""SQL layer re-computes the same numbers as the Python pipeline."""
import numpy as np
import pandas as pd
import pytest

from run_sql import connect


@pytest.fixture(scope="module")
def con():
    c = connect()
    c.execute((__import__("pathlib").Path(__file__).resolve().parents[1] / "sql" / "financial-validation.sql").read_text())
    yield c
    c.close()


def test_all_sql_validations_pass(con):
    df = con.execute("SELECT * FROM v_validation").df()
    assert (df.failing_rows == 0).all(), df[df.failing_rows != 0]


def test_sql_kpis_match_python(con, load):
    s = con.execute("SELECT entity_id, CAST(month AS DATE) AS month, revenue, gross_profit, operating_profit FROM v_kpi_monthly").df()
    p = load("kpi_monthly")
    s["month"] = pd.to_datetime(s.month)
    p = p.assign(month=pd.to_datetime(p.month))
    m = s.merge(p, on=["entity_id", "month"], suffixes=("_sql", "_py"))
    assert len(m) == len(p)
    for c in ("revenue", "gross_profit", "operating_profit"):
        assert np.allclose(m[c + "_sql"], m[c + "_py"], atol=0.05), c


def test_sql_technician_scorecard_matches_python(con, load):
    s = con.execute("SELECT tech_id, gross_profit FROM v_technician_scorecard").df().set_index("tech_id").gross_profit
    j = load("job_profitability").groupby("tech_id").gross_profit.sum()
    assert np.allclose(s.sort_index(), j.sort_index(), atol=0.05)


def test_sql_weekly_matches_python(con, load):
    s = con.execute("SELECT entity_id, SUM(amount) a FROM v_pnl_weekly GROUP BY 1 ORDER BY 1").df()
    p = load("pnl_weekly").groupby("entity_id").amount.sum()
    assert np.allclose(s.a.values, p.values, atol=1)
