import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
sys.path.insert(0, str(ROOT / "python"))


@pytest.fixture(scope="session")
def manifest():
    return json.loads((ROOT / "data" / "raw" / "shared" / "scenario_manifest.json").read_text())


@pytest.fixture(scope="session")
def load():
    cache = {}

    def _load(name, **kw):
        key = (name, repr(sorted(kw.items())))
        if key not in cache:
            cache[key] = pd.read_csv(PROC / f"{name}.csv", keep_default_na=False, low_memory=False, **kw)
        return cache[key]
    return _load


@pytest.fixture(scope="session")
def exceptions(load):
    return load("exception_log")
