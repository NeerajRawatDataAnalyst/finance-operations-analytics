"""Unit tests for source standardization helpers."""
import pandas as pd
import pytest

from data_processing import extract_invoice_ref, money


@pytest.mark.parametrize("raw,expected", [
    ("$1,234.56", 1234.56), ("-$12.00", -12.0), ("+ $250.00", 250.0), ("- $4.85", -4.85), ("$0.00", 0.0)])
def test_money_parser(raw, expected):
    assert money(pd.Series([raw]))[0] == expected


@pytest.mark.parametrize("memo,expected", [
    ("Invoice HCP-10234", "HCP-10234"), ("INV HCP-10234-R", "HCP-10234-R"), ("invoice 10234", "HCP-10234"),
    ("#10234", "HCP-10234"), ("inv 10234", "HCP-10234"), ("fridge repair thanks", ""), ("", ""), (None, "")])
def test_invoice_reference_extraction(memo, expected):
    assert extract_invoice_ref(memo) == expected


def test_every_expense_has_an_account(load):
    ex = load("stg_expenses")
    assert ex.account_code.notna().all() and (ex.account_code.astype(str) != "").all()


def test_uncategorized_expenses_are_flagged_not_dropped(load):
    ex = load("stg_expenses")
    review = ex[ex.needs_review]
    assert len(review) > 0
    assert (review.account_code.astype(str) == "6099").all()
