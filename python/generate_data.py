"""
Synthetic data generator for the Finance & Operations Analytics case studies.

ALL DATA PRODUCED BY THIS SCRIPT IS SYNTHETIC. Company names, people, creators,
customers and amounts are fictional. Any resemblance to a real business or
person is coincidental.

The generator is scenario-driven: docs/business-scenarios.md describes the two
businesses, how they operate and the events that happen to them (price changes,
a new location, a viral video, a leaked discount code, supplier over-billing...).
This script simulates those operations day by day and writes the records each
source system would export (Housecall Pro, Square, Zelle, Venmo, cash log,
Shopify, TikTok Shop, creator invoices, bank and card feeds) into data/raw/.

Source exports are deliberately not clean: date formats, currency strings,
duplicate export rows, missing invoice references and free-text memos are
reproduced so that python/data_processing.py and python/reconciliation.py have
real work to do.

data/raw/shared/scenario_manifest.json lists every planted issue so that the
tests can prove the reconciliation finds them.

Run:  python python/generate_data.py
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261130
START = date(2024, 1, 1)
END = date(2026, 11, 30)          # last closed month: November 2026
AS_OF = END
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

rng = np.random.default_rng(SEED)
MANIFEST: dict = {"as_of": AS_OF.isoformat(), "seed": SEED, "appliance_repair": {}, "beauty_brand": {}}


def daterange(a: date, b: date):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def month_start(d: date) -> date:
    return d.replace(day=1)


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


def r2(x: float) -> float:
    return float(round(x + 1e-9, 2))


def thanksgiving(y: int) -> date:
    d = date(y, 11, 1)
    while d.weekday() != 3:
        d += timedelta(days=1)
    return d + timedelta(days=21)


HOLIDAYS = set()
for _y in (2024, 2025, 2026):
    HOLIDAYS |= {date(_y, 1, 1), date(_y, 7, 4), thanksgiving(_y), date(_y, 12, 25)}

FIRST = ["James", "Maria", "Robert", "Linda", "Michael", "Patricia", "David", "Jennifer", "William", "Elizabeth",
         "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", "Daniel", "Nancy",
         "Matthew", "Lisa", "Anthony", "Betty", "Mark", "Sandra", "Steven", "Ashley", "Paul", "Kimberly",
         "Andrew", "Emily", "Joshua", "Donna", "Kenneth", "Michelle", "Kevin", "Carol", "Brian", "Amanda",
         "Wei", "Mei", "Raj", "Anita", "Carlos", "Lucia", "Omar", "Fatima", "Hiro", "Yuki", "Tunde", "Amara",
         "Sofia", "Mateo", "Grace", "Noah", "Olivia", "Liam", "Ava", "Ethan"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
        "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
        "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
        "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green",
        "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts", "Patel",
        "Chen", "Okafor", "Tanaka", "Kowalski", "Haddad", "Singh", "Murphy", "Reyes", "Cruz"]


def person_name() -> str:
    return f"{FIRST[rng.integers(len(FIRST))]} {LAST[rng.integers(len(LAST))]}"


def write(df: pd.DataFrame, rel: str):
    p = RAW / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False)
    print(f"  wrote {rel:55s} {len(df):>7,} rows")


# =============================================================================
# CASE A  -  Northpoint Appliance Repair (fictional), Dallas-Fort Worth
# =============================================================================
@dataclass
class Tech:
    tech_id: str
    name: str
    location_id: str
    hire_date: date
    term_date: date | None
    commission_pct: float
    jobs_per_day: float
    ticket_factor: float
    callback_rate: float
    parts_factor: float


LOCATIONS = pd.DataFrame([
    ("L01", "North Dallas", "Dallas", "TX", "2019-04-01", 3800),
    ("L02", "Fort Worth", "Fort Worth", "TX", "2021-09-01", 3200),
    ("L03", "Frisco", "Frisco", "TX", "2025-07-01", 4100),
], columns=["location_id", "location_name", "city", "state", "open_date", "monthly_rent"])

TECHS = [
    Tech("T01", "Marcus Reed", "L01", date(2020, 3, 2), None, 0.42, 3.55, 1.06, 0.030, 0.97),
    Tech("T02", "Diego Alvarez", "L01", date(2021, 6, 7), None, 0.40, 3.30, 1.00, 0.035, 1.00),
    Tech("T03", "Priya Nair", "L02", date(2021, 9, 13), None, 0.40, 3.40, 1.03, 0.028, 0.98),
    Tech("T04", "Kevin Brooks", "L02", date(2022, 2, 14), None, 0.38, 3.00, 0.95, 0.050, 1.08),
    Tech("T05", "Jamal Carter", "L01", date(2022, 8, 1), date(2025, 3, 14), 0.38, 3.10, 0.98, 0.040, 1.02),
    Tech("T06", "Ethan Walsh", "L02", date(2024, 5, 6), None, 0.35, 3.15, 0.97, 0.045, 1.03),
    Tech("T07", "Tyler Grant", "L01", date(2024, 9, 9), None, 0.35, 3.20, 0.93, 0.115, 1.38),
    Tech("T08", "Samuel Ortiz", "L01", date(2025, 3, 3), None, 0.35, 3.25, 1.00, 0.040, 1.00),
    Tech("T09", "Aaron Kim", "L03", date(2025, 6, 23), None, 0.38, 3.35, 1.02, 0.032, 0.99),
    Tech("T10", "Luis Romero", "L03", date(2025, 7, 1), None, 0.35, 3.10, 0.98, 0.042, 1.01),
    Tech("T11", "Nate Foster", "L03", date(2026, 2, 2), None, 0.35, 3.10, 0.97, 0.040, 1.00),
    Tech("T12", "Chris Holt", "L02", date(2026, 5, 4), None, 0.35, 3.05, 0.99, 0.038, 1.00),
]

APPLIANCES = ["Refrigerator", "Washer", "Dryer", "Dishwasher", "Oven/Range", "Other"]
APP_BASE_W = np.array([0.30, 0.22, 0.16, 0.14, 0.13, 0.05])
LABOR_MED = {"Refrigerator": 235, "Washer": 185, "Dryer": 165, "Dishwasher": 175, "Oven/Range": 195, "Other": 125}
PARTS_MED = {"Refrigerator": 105, "Washer": 72, "Dryer": 44, "Dishwasher": 62, "Oven/Range": 78, "Other": 34}
SUPPLIERS = pd.DataFrame([
    ("S01", "Apex Appliance Parts", "Net 30", "ACH"),
    ("S02", "PartsHub Wholesale", "Net 30", "ACH"),
    ("S03", "Metro OEM Supply", "Net 15", "Card"),
], columns=["supplier_id", "supplier_name", "terms", "pay_method"])

PROPERTY_MANAGERS = [
    ("Lone Star Property Group", "slow"), ("Trinity Residential Mgmt", "ok"), ("Oakline Rentals", "ok"),
    ("Bluebonnet Living", "ok"), ("Cedar Ridge HOA Services", "partial"), ("Metroplex Homes LLC", "ok"),
    ("Prairie View Apartments", "ok"), ("Summit Leasing Co", "ok"), ("Redbud Realty Mgmt", "ok"),
    ("Westgate Property Partners", "ok"), ("Elm Street Holdings", "ok"), ("Brazos Rental Homes", "ok"),
    ("Pecan Grove Communities", "ok"), ("Northlake Asset Mgmt", "ok"),
]
SALES_TAX = 0.0825            # Texas combined rate assumption, charged on parts only
SQUARE_PCT, SQUARE_FIXED = 0.026, 0.15
VENMO_PCT, VENMO_FIXED = 0.019, 0.10


def appliance_weights(d: date) -> np.ndarray:
    w = APP_BASE_W.copy()
    if d.month in (6, 7, 8):
        w[0] *= 1.45                       # refrigerators fail in the Texas heat
    if d.month in (11, 12):
        w[4] *= 1.6                        # ovens before Thanksgiving / holidays
    return w / w.sum()


def a_season(d: date) -> float:
    return {1: 0.93, 2: 0.88, 3: 0.97, 4: 1.0, 5: 1.04, 6: 1.12, 7: 1.16, 8: 1.13, 9: 1.0, 10: 0.98,
            11: 1.05, 12: 1.02}[d.month]


def l03_demand(d: date) -> float:
    """Frisco is a new market: demand builds over ~8 months after opening."""
    if d < date(2025, 7, 1):
        return 0.0
    months = (d.year - 2025) * 12 + d.month - 7 + d.day / 30
    return min(1.0, 0.52 + 0.06 * months)


def gen_appliance_repair():
    print("Case A - appliance repair")
    m = MANIFEST["appliance_repair"]
    # ---- customers --------------------------------------------------------
    pms = [{"customer_id": f"PM{i + 1:03d}", "customer_name": n, "customer_type": "Property Manager",
            "payment_terms": "Net 30", "behaviour": b} for i, (n, b) in enumerate(PROPERTY_MANAGERS)]
    residential: list[dict] = []
    jobs, cb_queue = [], []
    job_seq, inv_seq = 50000, 10000
    ramp = {}
    for t in TECHS:
        ramp[t.tech_id] = t.hire_date

    def new_res_customer(loc):
        cid = f"C{len(residential) + 1:05d}"
        residential.append({"customer_id": cid, "customer_name": person_name(), "customer_type": "Residential",
                            "payment_terms": "Due on receipt", "behaviour": "res", "home_location": loc})
        return residential[-1]

    for d in daterange(START, END):
        if d.weekday() == 6 or d in HOLIDAYS:
            continue
        dow = 0.62 if d.weekday() == 5 else 1.0
        for t in TECHS:
            if d < t.hire_date or (t.term_date and d > t.term_date):
                continue
            wk = (d - t.hire_date).days / 7
            ramp_f = min(1.0, 0.5 + 0.05 * wk)
            loc_f = l03_demand(d) if t.location_id == "L03" else 1.0
            growth = 1 + 0.035 * ((d - START).days / 365)
            lam = t.jobs_per_day * a_season(d) * dow * ramp_f * loc_f * growth
            # vacation days
            if rng.random() < 0.035:
                continue
            n = rng.poisson(lam)
            for _ in range(n):
                job_seq += 1
                is_pm = rng.random() < 0.12
                if is_pm:
                    cust = pms[rng.integers(len(pms))]
                else:
                    if residential and rng.random() < 0.18:
                        cust = residential[rng.integers(len(residential))]
                    else:
                        cust = new_res_customer(t.location_id)
                app = APPLIANCES[rng.choice(6, p=appliance_weights(d))]
                u = rng.random()
                job_type = "Repair" if u < 0.775 else ("Diagnostic Only" if u < 0.955 else "Maintenance")
                fee = 89.0 if d < date(2025, 4, 1) else 99.0
                labor_mult = 1.05 if d >= date(2026, 1, 1) else 1.0
                labor = parts_list = parts_cost = 0.0
                supplier = ""
                if job_type == "Repair":
                    labor = r2(LABOR_MED[app] * t.ticket_factor * labor_mult * math.exp(rng.normal(0, 0.33)))
                    if rng.random() > 0.12:
                        base = PARTS_MED[app] * math.exp(rng.normal(0, 0.6))
                        supplier = rng.choice(["S01", "S02", "S03"], p=[0.6, 0.3, 0.1])
                        if app == "Refrigerator" and rng.random() < 0.4:
                            supplier = "S03"
                        sup_f = 1.08 if (supplier == "S01" and d >= date(2026, 1, 1)) else 1.0
                        parts_list = r2(base * 1.6)                    # customer price book
                        parts_cost = r2(base * t.parts_factor * sup_f)  # what we pay
                elif job_type == "Maintenance":
                    labor = 149.0 - fee
                discount = 0.0
                if job_type == "Repair" and rng.random() < 0.08:
                    discount = r2(labor * 0.10)                         # senior / military
                elif job_type == "Repair" and rng.random() < 0.05:
                    discount = 25.0                                     # mailer coupon
                tax = r2(parts_list * SALES_TAX)
                jobs.append(dict(job_id=f"J{job_seq}", job_date=d, tech_id=t.tech_id, location_id=t.location_id,
                                 customer_id=cust["customer_id"], customer_name=cust["customer_name"],
                                 customer_type=cust["customer_type"], appliance=app, job_type=job_type,
                                 service_fee=fee, labor_amount=labor, parts_amount=parts_list,
                                 discount_amount=discount, sales_tax=tax, parts_cost=parts_cost,
                                 parts_supplier_id=supplier, callback_of=""))
                if job_type == "Repair" and rng.random() < t.callback_rate:
                    cb_queue.append((d + timedelta(days=int(rng.integers(3, 15))), jobs[-1], t))
        # callbacks due today
        due = [c for c in cb_queue if c[0] == d]
        for c in due:
            cb_queue.remove(c)
            _, orig, t = c
            if t.term_date and d > t.term_date:
                continue
            job_seq += 1
            pc = 0.0
            sup = ""
            if rng.random() < 0.45:
                sup = orig["parts_supplier_id"] or "S01"
                pc = r2(PARTS_MED[orig["appliance"]] * 0.6 * math.exp(rng.normal(0, 0.5)) * t.parts_factor)
            jobs.append(dict(job_id=f"J{job_seq}", job_date=d, tech_id=t.tech_id, location_id=t.location_id,
                             customer_id=orig["customer_id"], customer_name=orig["customer_name"],
                             customer_type=orig["customer_type"], appliance=orig["appliance"],
                             job_type="Warranty Callback", service_fee=0.0, labor_amount=0.0, parts_amount=0.0,
                             discount_amount=0.0, sales_tax=0.0, parts_cost=pc, parts_supplier_id=sup,
                             callback_of=orig["job_id"]))
        # move skipped callbacks on Sundays / holidays forward
        cb_queue = [((c[0] + timedelta(days=1)) if c[0] <= d else c[0], c[1], c[2]) for c in cb_queue]

    jobs_df = pd.DataFrame(jobs).sort_values(["job_date", "job_id"]).reset_index(drop=True)
    jobs_df["invoice_total"] = (jobs_df.service_fee + jobs_df.labor_amount + jobs_df.parts_amount
                                - jobs_df.discount_amount + jobs_df.sales_tax).round(2)
    # invoice numbers (callbacks have a $0 invoice too, as Housecall Pro does)
    jobs_df["invoice_number"] = [f"HCP-{inv_seq + i + 1}" for i in range(len(jobs_df))]
    jobs_df["invoice_date"] = jobs_df["job_date"]
    jobs_df["invoice_status"] = "Issued"
    cust_lookup = {c["customer_id"]: c for c in pms + residential}

    # voided & re-issued invoices (customer disputed line item, office re-issued)
    void_idx = rng.choice(jobs_df.index[(jobs_df.invoice_total > 150) & (jobs_df.job_date < pd.Timestamp(2026, 11, 1).date())], 18, replace=False)
    reissues = []
    for i in void_idx:
        row = jobs_df.loc[i].copy()
        jobs_df.loc[i, "invoice_status"] = "Void"
        row["invoice_number"] = row["invoice_number"] + "-R"
        row["labor_amount"] = r2(row["labor_amount"] * 0.9)
        row["invoice_total"] = r2(row.service_fee + row.labor_amount + row.parts_amount - row.discount_amount + row.sales_tax)
        reissues.append(row)
    jobs_df = pd.concat([jobs_df, pd.DataFrame(reissues)], ignore_index=True)
    m["voided_invoices"] = len(void_idx)

    # ---- payments -----------------------------------------------------------
    square, zelle, venmo, cashlog, refunds_truth = [], [], [], [], []
    truth = []   # internal truth of every real money movement (not exported)
    sq_seq, z_seq, v_seq = 0, 0, 0
    pm_beh = {p["customer_id"]: p["behaviour"] for p in pms}
    outstanding_plan = []
    planted = {"partial_payment_invoices": 0, "double_paid_invoices": 0, "refunded_invoices": 0}

    def zelle_share(d):
        return 0.13 + 0.10 * (d - START).days / (END - START).days

    def pay(inv, amt, pdate, method, ref_style=None):
        nonlocal sq_seq, z_seq, v_seq
        if pdate > END:
            return
        amt = r2(amt)
        rec = dict(invoice_number=inv["invoice_number"], customer_name=inv["customer_name"], amount=amt,
                   date=pdate, method=method)
        truth.append(rec)
        if method == "Square":
            sq_seq += 1
            fee = r2(amt * SQUARE_PCT + SQUARE_FIXED)
            square.append(dict(Date=pdate.strftime("%m/%d/%Y"), Time=f"{rng.integers(8, 19):02d}:{rng.integers(60):02d}:{rng.integers(60):02d}",
                               **{"Transaction ID": f"SQ{pdate.strftime('%y%m%d')}{sq_seq:06d}",
                                  "Event Type": "Payment", "Gross Sales": f"${amt:,.2f}", "Fees": f"-${fee:,.2f}",
                                  "Net Total": f"${amt - fee:,.2f}",
                                  "Description": f"Invoice {inv['invoice_number']}" if rng.random() < 0.93 else "Appliance repair",
                                  "Customer Name": inv["customer_name"], "Card Brand": rng.choice(["Visa", "Mastercard", "Amex", "Discover"], p=[.55, .27, .12, .06]),
                                  "Location": inv["location_id"]}))
        elif method == "Zelle":
            z_seq += 1
            payer = inv["customer_name"]
            if inv["customer_type"] == "Residential" and rng.random() < 0.15:
                payer = f"{FIRST[rng.integers(len(FIRST))]} {inv['customer_name'].split()[-1]}"   # spouse pays
            num = inv["invoice_number"].replace("HCP-", "")
            memo = rng.choice([f"INV {inv['invoice_number']}", f"invoice {num}", f"#{num}", "appliance repair",
                               "fridge repair thanks", "", f"{inv['invoice_number']}"],
                              p=[.25, .15, .12, .18, .1, .12, .08])
            zelle.append(dict(posting_date=pdate.isoformat(), description=f"ZELLE FROM {payer.upper()} ON {pdate.strftime('%m/%d')} REF # ZL{z_seq:07d} {memo}".strip(),
                              amount=amt, type="CREDIT", bank_ref=f"ZL{z_seq:07d}"))
        elif method == "Venmo":
            v_seq += 1
            fee = r2(amt * VENMO_PCT + VENMO_FIXED)
            note = rng.choice([f"{inv['invoice_number']}", "repair", "🔧 dryer fix", "service call", f"inv {inv['invoice_number'][4:]}"],
                              p=[.3, .25, .15, .2, .1])
            venmo.append(dict(ID=f"V{3900000000 + v_seq}", Datetime=f"{pdate.isoformat()}T{rng.integers(8, 20):02d}:{rng.integers(60):02d}:00",
                              Type="Payment", Status="Complete", Note=note, From=inv["customer_name"],
                              To="Northpoint Appliance Repair", **{"Amount (total)": f"+ ${amt:,.2f}", "Fee (total)": f"- ${fee:,.2f}",
                                                                    "Net": f"${amt - fee:,.2f}"}))
        else:  # Cash / Check
            cashlog.append(dict(collected_date=pdate.isoformat(), tech_id=inv["tech_id"], customer=inv["customer_name"],
                                invoice_ref=inv["invoice_number"] if rng.random() < 0.9 else "",
                                method=method, check_number=str(rng.integers(1000, 9999)) if method == "Check" else "",
                                amount_collected=amt))

    active = jobs_df[(jobs_df.invoice_status == "Issued") & (jobs_df.invoice_total > 0)]
    for _, inv in active.iterrows():
        d = inv.job_date
        total = inv.invoice_total
        if inv.customer_type == "Property Manager":
            beh = pm_beh[inv.customer_id]
            method = "Check" if rng.random() < 0.55 else "Zelle"
            if beh == "slow":
                lag = int(rng.integers(55, 130))
                if d >= date(2026, 3, 1) and rng.random() < 0.55:
                    lag = 999   # stopped paying: credit-control issue
            else:
                lag = int(rng.integers(12, 48))
            if beh == "partial" and rng.random() < 0.35:
                planted["partial_payment_invoices"] += 1
                pay(inv, total * 0.9, d + timedelta(days=lag), method)    # short-pays 10% (disputed trip charge)
                continue
            pay(inv, total, d + timedelta(days=lag), method)
            continue
        u = rng.random()
        zs = zelle_share(d)
        method = rng.choice(["Square", "Cash", "Zelle", "Venmo", "Check"], p=[0.70 - zs, 0.10, zs, 0.07, 0.13 - 0.0])
        if u < 0.016:       # partial now, rest later (or never)
            planted["partial_payment_invoices"] += 1
            first = r2(total * rng.choice([0.5, 0.6, 0.7]))
            pay(inv, first, d, method)
            if rng.random() < 0.8:
                pay(inv, total - first, d + timedelta(days=int(rng.integers(7, 35))),
                    rng.choice(["Square", "Zelle", "Venmo"]))
        elif u < 0.028:     # never pays -> outstanding, later written off
            outstanding_plan.append(inv.invoice_number)
        elif u < 0.115:     # pays within a few days
            pay(inv, total, d + timedelta(days=int(rng.integers(1, 11))), method)
        else:
            pay(inv, total, d, method)
        # customer pays twice by mistake
        if u > 0.115 and rng.random() < 0.0028:
            planted["double_paid_invoices"] += 1
            pay(inv, total, d + timedelta(days=int(rng.integers(1, 6))), "Zelle")
        # disputes -> Square refund
        if method == "Square" and u > 0.115 and rng.random() < 0.009:
            rdate = d + timedelta(days=int(rng.integers(3, 21)))
            if rdate <= END:
                ramt = r2(total * rng.choice([0.2, 0.35, 0.5, 1.0]))
                planted["refunded_invoices"] += 1
                sq_seq += 1
                square.append(dict(Date=rdate.strftime("%m/%d/%Y"), Time="10:15:00",
                                   **{"Transaction ID": f"SQ{rdate.strftime('%y%m%d')}{sq_seq:06d}", "Event Type": "Refund",
                                      "Gross Sales": f"-${ramt:,.2f}", "Fees": "$0.00", "Net Total": f"-${ramt:,.2f}",
                                      "Description": f"Refund Invoice {inv['invoice_number']}",
                                      "Customer Name": inv["customer_name"], "Card Brand": "Visa", "Location": inv["location_id"]}))
                refunds_truth.append(dict(invoice_number=inv.invoice_number, amount=ramt, date=rdate))

    m.update(planted)
    m["never_paid_invoices_planned"] = len(outstanding_plan)

    # Square export glitch: exact duplicate rows
    sq = pd.DataFrame(square)
    dup_rows = sq.sample(frac=0.005, random_state=7)
    sq = pd.concat([sq, dup_rows]).sort_values(["Date", "Time"]).reset_index(drop=True)
    m["square_duplicate_export_rows"] = len(dup_rows)

    # unidentified deposits (not customer payments: owner transfer, vendor rebate, unknown)
    zel = pd.DataFrame(zelle)
    unk = []
    for i, (dt, desc, amt) in enumerate([
        (date(2024, 6, 14), "ZELLE FROM R HOLLAND REF # ZLX000001 ", 180.00),
        (date(2025, 2, 3), "ZELLE FROM UNKNOWN SENDER REF # ZLX000002 thanks", 260.00),
        (date(2025, 9, 22), "ZELLE FROM ACCT 4471 REF # ZLX000003 ", 95.00),
        (date(2026, 4, 8), "ZELLE FROM B TRAN REF # ZLX000004 deposit", 150.00),
        (date(2026, 10, 19), "ZELLE FROM K OYELARAN REF # ZLX000005 ", 312.50),
        (date(2026, 11, 24), "ZELLE FROM J SMYTHE REF # ZLX000006 repair", 228.40),
    ]):
        unk.append(dict(posting_date=dt.isoformat(), description=desc, amount=amt, type="CREDIT", bank_ref=f"ZLX{i + 1:06d}"))
    zel = pd.concat([zel, pd.DataFrame(unk)]).sort_values("posting_date").reset_index(drop=True)
    m["unidentified_deposits"] = len(unk)

    # cash deposit shortages: the bank deposit is less than the cash log
    cl = pd.DataFrame(cashlog)
    cl["deposit_date"] = (pd.to_datetime(cl.collected_date) + pd.to_timedelta(rng.integers(0, 3, len(cl)), unit="D")).dt.date.astype(str)
    cl["amount_deposited"] = cl["amount_collected"]
    short_idx = rng.choice(cl.index[cl.method == "Cash"], 5, replace=False)
    for i in short_idx:
        cl.loc[i, "amount_deposited"] = r2(cl.loc[i, "amount_collected"] - rng.choice([20, 40, 50, 100]))
    m["cash_deposit_shortages"] = len(short_idx)

    # ---- write-offs: residential invoices unpaid 120+ days are written off at month end
    paid_amt = pd.DataFrame(truth).groupby("invoice_number").amount.sum() if truth else pd.Series(dtype=float)

    # ---- supplier invoices & payments ------------------------------------------
    parts = jobs_df[(jobs_df.parts_cost > 0) & (jobs_df.invoice_status == "Issued") | ((jobs_df.parts_cost > 0) & jobs_df.invoice_number.str.endswith("-R"))].copy()
    parts = jobs_df[jobs_df.parts_cost > 0].copy()
    parts = parts[~((parts.invoice_status == "Void"))]
    parts["week_end"] = parts.job_date.apply(lambda x: x + timedelta(days=(4 - x.weekday()) % 7))
    sinv = parts.groupby(["parts_supplier_id", "location_id", "week_end"]).agg(parts_cost=("parts_cost", "sum"), lines=("job_id", "count")).reset_index()
    sinv["freight"] = 15.0
    sinv["invoice_amount"] = (sinv.parts_cost + sinv.freight).round(2)
    sinv["supplier_invoice_no"] = [f"{s}-{20000 + i}" for i, s in enumerate(sinv.parts_supplier_id)]
    sinv["invoice_date"] = sinv.week_end
    terms = {"S01": 30, "S02": 30, "S03": 15}
    sinv["due_date"] = [d + timedelta(days=terms[s]) for d, s in zip(sinv.invoice_date, sinv.parts_supplier_id)]
    # planted: PartsHub bills a part twice (not used on any job)
    ob = sinv[(sinv.parts_supplier_id == "S02") & (sinv.invoice_date.apply(lambda x: x.year == 2026 and x.month == 6))].index[1]
    sinv.loc[ob, "invoice_amount"] = r2(sinv.loc[ob, "invoice_amount"] + 412.60)
    sinv.loc[ob, "lines"] += 1
    m["supplier_overbilled_invoice"] = {"supplier_invoice_no": sinv.loc[ob, "supplier_invoice_no"], "overbilled_amount": 412.60}
    spay = []
    for _, r in sinv.iterrows():
        pd_ = r.due_date + timedelta(days=int(rng.integers(-3, 4)))
        if pd_ > END:
            continue
        amt = r.invoice_amount
        if r.name == ob:
            amt = r2(amt - 412.60)       # AP disputed and short-paid; credit pending
        spay.append(dict(payment_date=pd_, supplier_id=r.parts_supplier_id, supplier_invoice_no=r.supplier_invoice_no,
                         amount=amt, method="ACH" if r.parts_supplier_id != "S03" else "Card",
                         reference=f"AP{len(spay) + 1:06d}"))
    # planted: Apex invoice paid twice in Oct 2025
    dupe = next(p for p in spay if p["supplier_id"] == "S01" and p["payment_date"].year == 2025 and p["payment_date"].month == 10)
    spay.append({**dupe, "payment_date": dupe["payment_date"] + timedelta(days=6), "reference": f"AP{len(spay) + 1:06d}"})
    m["supplier_duplicate_payment"] = {"supplier_invoice_no": dupe["supplier_invoice_no"], "amount": dupe["amount"]}
    spay_df = pd.DataFrame(spay).sort_values("payment_date")

    # ---- technician payouts (bi-weekly commission) ------------------------------
    exp_tax = []
    jobs_df["commission_base"] = np.where(jobs_df.job_type == "Warranty Callback", 0.0,
                                          jobs_df.service_fee + jobs_df.labor_amount - jobs_df.discount_amount)
    pct = {t.tech_id: t.commission_pct for t in TECHS}
    payouts = []
    p_start = START
    while p_start <= END:
        p_end = p_start + timedelta(days=13)
        pay_date = p_end + timedelta(days=5)
        sl = jobs_df[(jobs_df.job_date >= p_start) & (jobs_df.job_date <= p_end) & (jobs_df.invoice_status == "Issued")
                     | ((jobs_df.job_date >= p_start) & (jobs_df.job_date <= p_end) & jobs_df.invoice_number.str.endswith("-R"))]
        for tid, g in sl.groupby("tech_id"):
            gross = r2(g.commission_base.sum() * pct[tid])
            paid = gross
            if tid == "T04" and p_start == date(2025, 11, 3):
                paid = r2(gross + 640.00)     # payroll keyed a job twice
            payouts.append(dict(payout_id=f"PO{len(payouts) + 1:05d}", tech_id=tid, period_start=p_start, period_end=p_end,
                                jobs=len(g), commission_base=r2(g.commission_base.sum()), commission_pct=pct[tid],
                                commission_due=gross, amount_paid=paid if pay_date <= END else 0.0,
                                pay_date=pay_date if pay_date <= END else None,
                                status="Paid" if pay_date <= END else "Scheduled"))
        p_start = p_end + timedelta(days=1)
    for p_ in payouts:
        if p_["pay_date"]:
            exp_tax.append((p_["pay_date"], p_["commission_due"] * 0.105))
    m["technician_overpayment"] = {"tech_id": "T04", "period_start": "2025-11-03", "amount": 640.00}

    # ---- operating expenses (bank + card feed, uncategorized) --------------------
    exp = []

    def e(d, desc, amt, acct="Operating", src="Bank"):
        if START <= d <= END:
            exp.append(dict(txn_date=d.isoformat(), description=desc, amount=-r2(amt), account=src))

    loc_open = {"L01": START, "L02": START, "L03": date(2025, 7, 1)}
    rents = dict(zip(LOCATIONS.location_id, LOCATIONS.monthly_rent))
    ms = START
    while ms <= END:
        mon = ms
        n_tech = sum(1 for t in TECHS if t.hire_date <= mon + timedelta(days=14) and (not t.term_date or t.term_date >= mon))
        for l, od in loc_open.items():
            if od <= mon:
                e(mon, f"ACH DEBIT {LOCATIONS.set_index('location_id').loc[l, 'location_name'].upper()} LANDLORD LLC RENT", rents[l] * (1.03 if mon.year == 2026 else 1.0))
        e(mon + timedelta(days=2), "ENTERPRISE FLEET LEASE AUTOPAY", 905 * n_tech)
        e(mon + timedelta(days=4), "PROGRESSIVE COMMERCIAL AUTO INS", 265 * n_tech * (1.12 if mon >= date(2025, 3, 1) else 1.0))
        e(mon + timedelta(days=5), "TEXAS MUTUAL GL INSTALLMENT", 800 if mon < date(2025, 3, 1) else (945 if mon < date(2026, 3, 1) else 1075))
        office_staff = 2 + (n_tech + 2) // 4             # dispatch / CSR team scales with technicians
        for half in (14, 27):
            e(mon + timedelta(days=half), "GUSTO PAYROLL NET PAY OFFICE", (office_staff * 3950 + 5200 + 8500) / 2 * (1.04 if mon.year >= 2025 else 1) * (1.03 if mon.year == 2026 else 1))
            e(mon + timedelta(days=half), "GUSTO TAX & BENEFITS", (office_staff * 3950 + 5200 + 8500) / 2 * 0.17)
        e(mon + timedelta(days=6), "HOUSECALL PRO SUBSCRIPTION", 329 if mon < date(2025, 1, 1) else 499, src="Card")
        e(mon + timedelta(days=8), "INTUIT *QBOOKS ONLINE", 90 if mon < date(2025, 6, 1) else 115, src="Card")
        e(mon + timedelta(days=9), "GOOGLE *WORKSPACE NORTHPOINT", 14 * (n_tech + office_staff + 2), src="Card")
        e(mon + timedelta(days=10), "RINGCENTRAL INC", 180 + 15 * n_tech, src="Card")
        e(mon + timedelta(days=11), "YELP INC ADS", 650, src="Card")
        e(mon + timedelta(days=20), "BRIGHTLINE BOOKKEEPING SVCS", 650 if mon.year < 2026 else 750)
        if mon.month == 3:
            e(mon + timedelta(days=24), "HARMON CPA GROUP TAX PREP", 3500 if mon.year == 2024 else 3800)
        if mon.month in (2, 5, 8, 11):
            e(mon + timedelta(days=12), "EDDM POSTAL MAILER CAMPAIGN", 2400 * (1.3 if mon.year == 2026 else 1))
        ms = add_months(ms, 1)
    # weekly variable: fuel, Google Local Services (scaled to job volume), tools
    wk = START
    jobs_by_week = jobs_df.assign(wk=jobs_df.job_date.apply(lambda x: x - timedelta(days=x.weekday()))).groupby("wk").agg(n=("job_id", "count"), rev=("invoice_total", "sum"))
    while wk <= END:
        if wk in jobs_by_week.index:
            n, rev = jobs_by_week.loc[wk]
            fuel_px = 1 + 0.08 * math.sin((wk - START).days / 365 * 2 * math.pi) + rng.normal(0, 0.03)
            for k in range(int(max(1, n // 25))):
                e(wk + timedelta(days=int(rng.integers(0, 6))), rng.choice(["SHELL OIL 5744", "EXXONMOBIL 4471", "QT 882", "CHEVRON 0211"]),
                  n * 6.1 * fuel_px / max(1, n // 25) * float(rng.uniform(0.85, 1.15)))
            e(wk + timedelta(days=1), "GOOGLE *ADS LOCAL SERVICES", rev * 0.074 * (1.2 if wk.month in (6, 7) else 1.0), src="Card")
            if rng.random() < 0.35:
                e(wk + timedelta(days=3), rng.choice(["HOME DEPOT #6512", "LOWES #1921", "HARBOR FREIGHT 551"]), float(rng.uniform(60, 420)), src="Card")
            if rng.random() < 0.15:
                e(wk + timedelta(days=4), "AMZN MKTP US*2K4" + str(rng.integers(100, 999)), float(rng.uniform(25, 260)), src="Card")
        wk += timedelta(days=7)
    # employer payroll taxes & workers comp on technician commission (paid with each payroll)
    for d_, amt_ in exp_tax:
        e(d_, "GUSTO TECH PAYROLL TAXES & WC", amt_)
    # vehicle maintenance
    for d_ in daterange(START, END):
        if d_.day == 18:
            e(d_, "FLEET MAINT - FIRESTONE COMPLETE AUTO", 140 * sum(1 for t in TECHS if t.hire_date <= d_ and (not t.term_date or t.term_date >= d_)) * float(rng.uniform(0.7, 1.4)))
    # unexpected / one-off
    one_offs = [(date(2024, 10, 3), "SERVPRO OF FORT WORTH WATER DMG", 2750.00),
                (date(2025, 6, 9), "DFW BUILDOUT CONTRACTORS FRISCO SHOP", 18500.00),
                (date(2025, 6, 20), "VAN WRAP SIGNS FRISCO", 3400.00),
                (date(2025, 8, 12), "AAMCO TRANSMISSION #208", 4800.00),
                (date(2026, 2, 9), "TOOL REPLACEMENT - THEFT VAN 7", 3200.00),
                (date(2026, 9, 15), "TX COMPTROLLER PENALTY & INT", 640.00)]
    for d, desc, amt in one_offs:
        e(d, desc, amt)
    # planted: Housecall Pro double-charged in March 2026, reversed in April
    e(date(2026, 3, 6), "HOUSECALL PRO SUBSCRIPTION", 499, src="Card")
    exp.append(dict(txn_date="2026-04-03", description="HOUSECALL PRO SUBSCRIPTION REFUND", amount=499.0, account="Card"))
    m["duplicate_vendor_charge"] = {"vendor": "HOUSECALL PRO", "date": "2026-03-06", "amount": 499.0, "reversed": "2026-04-03"}
    m["one_off_expenses"] = len(one_offs)
    # sales tax collected on parts is remitted to the Texas Comptroller on the 20th of the next month
    tax_m = jobs_df[jobs_df.invoice_status == "Issued"].assign(ym=jobs_df.job_date.apply(month_start)).groupby("ym").sales_tax.sum()
    for ym, amt in tax_m.items():
        e(add_months(ym, 1) + timedelta(days=19), "TX COMPTROLLER SALES TAX WEBFILE", amt)
    # owner distributions (quarterly) - balance sheet, not P&L
    for d, amt in [(date(2024, 4, 15), 30000), (date(2024, 7, 15), 35000), (date(2024, 10, 15), 40000), (date(2025, 1, 15), 40000),
                   (date(2025, 4, 15), 35000), (date(2025, 7, 15), 40000), (date(2025, 10, 15), 30000), (date(2026, 1, 15), 60000),
                   (date(2026, 4, 15), 80000), (date(2026, 7, 15), 90000), (date(2026, 10, 15), 100000)]:
        e(d, "ONLINE TRANSFER TO OWNER DISTRIBUTION", amt)

    # ---- outputs ----------------------------------------------------------------
    hcp = jobs_df.copy()
    hcp["job_date"] = hcp.job_date.astype(str)
    hcp["invoice_date"] = hcp.invoice_date.astype(str)
    techs = pd.DataFrame([t.__dict__ for t in TECHS])
    techs = techs[["tech_id", "name", "location_id", "hire_date", "term_date", "commission_pct"]].rename(columns={"name": "tech_name"})
    customers = pd.DataFrame(pms + residential).drop(columns=["behaviour", "home_location"], errors="ignore")
    write(hcp[["job_id", "invoice_number", "invoice_date", "invoice_status", "job_date", "tech_id", "location_id", "customer_id",
               "customer_name", "customer_type", "appliance", "job_type", "callback_of", "service_fee", "labor_amount", "parts_amount",
               "discount_amount", "sales_tax", "invoice_total", "parts_cost", "parts_supplier_id"]],
          "appliance_repair/housecall_pro_jobs_invoices.csv")
    write(customers, "appliance_repair/customers.csv")
    write(techs, "appliance_repair/technicians.csv")
    write(LOCATIONS, "appliance_repair/locations.csv")
    write(SUPPLIERS, "appliance_repair/suppliers.csv")
    write(sq, "appliance_repair/square_transactions.csv")
    write(zel, "appliance_repair/bank_zelle_credits.csv")
    write(pd.DataFrame(venmo), "appliance_repair/venmo_statement.csv")
    write(cl, "appliance_repair/cash_check_log.csv")
    write(sinv.rename(columns={"parts_supplier_id": "supplier_id"})[["supplier_invoice_no", "supplier_id", "location_id", "invoice_date", "due_date", "lines", "freight", "invoice_amount"]],
          "appliance_repair/supplier_invoices.csv")
    write(spay_df, "appliance_repair/supplier_payments.csv")
    write(pd.DataFrame(payouts), "appliance_repair/technician_payouts.csv")
    write(pd.DataFrame(exp).sort_values("txn_date"), "appliance_repair/bank_card_expenses.csv")
    m["jobs"] = int(len(jobs_df))
    return jobs_df


# =============================================================================
# CASE B  -  Fernwell Beauty Co. (fictional) DTC skincare brand + creators
# =============================================================================
PRODUCTS = pd.DataFrame([
    ("FW-SER-01", "Vitamin C Glow Serum", "Serum", 38.0, 7.20, "2022-03-01", 1.00),
    ("FW-MOI-01", "Barrier Repair Moisturizer", "Moisturizer", 32.0, 6.10, "2022-03-01", 0.95),
    ("FW-CLN-01", "Gentle Gel Cleanser", "Cleanser", 22.0, 4.30, "2022-03-01", 0.85),
    ("FW-LIP-01", "Tinted Lip Oil", "Lip", 18.0, 2.90, "2023-05-01", 0.70),
    ("FW-SPF-01", "Daily Mineral SPF 40", "Sun Care", 29.0, 11.80, "2023-03-01", 0.60),
    ("FW-MSK-01", "Overnight Clay Mask", "Mask", 26.0, 5.40, "2022-09-01", 0.45),
    ("FW-BND-01", "Glow Routine Bundle", "Bundle", 79.0, 17.60, "2023-01-01", 0.40),
    ("FW-EYE-01", "Peptide Eye Cream", "Eye", 34.0, 6.80, "2025-03-10", 0.55),
    ("FW-BDY-01", "Body Glow Oil", "Body", 30.0, 8.90, "2026-04-06", 0.50),
], columns=["sku", "product_name", "category", "list_price", "unit_cogs", "launch_date", "base_weight"])
RETURN_RATE = {"FW-SER-01": .03, "FW-MOI-01": .025, "FW-CLN-01": .02, "FW-LIP-01": .02, "FW-SPF-01": .095,
               "FW-MSK-01": .03, "FW-BND-01": .035, "FW-EYE-01": .04, "FW-BDY-01": .03}

CREATORS = pd.DataFrame([
    # id, handle, platform, tier, followers, fee/video, commission, videos/mo, start, end, focus sku, audience fit
    ("CR01", "@glowwithmaya", "TikTok", "Micro", 85000, 350, 0.10, 4, "2024-01-01", "", "FW-SER-01", 1.15),
    ("CR02", "@skinbyjess", "Instagram", "Mid", 240000, 1100, 0.00, 2, "2024-01-01", "2025-06-30", "FW-MOI-01", 0.45),
    ("CR03", "@dermdaniel", "YouTube", "Mid", 310000, 1800, 0.00, 1, "2024-04-01", "", "FW-BND-01", 1.25),
    ("CR04", "@lipsbyluna", "TikTok", "Nano", 18000, 150, 0.12, 6, "2024-08-01", "", "FW-LIP-01", 1.6),
    ("CR05", "@cleanbeautykai", "TikTok", "Micro", 60000, 250, 0.00, 4, "2024-03-01", "", "FW-CLN-01", 0.95),
    ("CR06", "@thesunscreengirl", "Instagram", "Micro", 95000, 400, 0.00, 3, "2025-04-01", "", "FW-SPF-01", 0.85),
    ("CR07", "@routinewithrae", "TikTok", "Micro", 120000, 300, 0.10, 4, "2024-06-01", "", "FW-SER-01", 1.05),
    ("CR08", "@minimalmuse", "Instagram", "Nano", 25000, 0, 0.00, 2, "2024-02-01", "", "FW-MSK-01", 0.8),
    ("CR09", "@bodyglowbella", "TikTok", "Micro", 70000, 275, 0.08, 4, "2026-04-01", "", "FW-BDY-01", 1.0),
    ("CR10", "@skincarebyomar", "YouTube", "Micro", 55000, 600, 0.00, 1, "2025-01-01", "2025-12-31", "FW-EYE-01", 0.7),
    ("CR11", "@dewyday", "TikTok", "Nano", 30000, 175, 0.00, 5, "2025-05-01", "2026-06-30", "FW-LIP-01", 0.9),
    ("CR12", "@glamgrandma", "TikTok", "Mid", 400000, 1500, 0.00, 2, "2025-09-01", "", "FW-EYE-01", 0.38),
    ("CR13", "@acnejourneyzoe", "TikTok", "Micro", 80000, 325, 0.00, 4, "2024-10-01", "2026-03-31", "FW-CLN-01", 1.1),
    ("CR14", "@latteandlotion", "Instagram", "Nano", 15000, 120, 0.00, 3, "2026-01-01", "", "FW-MOI-01", 0.9),
], columns=["creator_id", "handle", "platform", "tier", "followers", "fee_per_video", "commission_pct",
            "videos_per_month", "contract_start", "contract_end", "focus_sku", "audience_fit"])
CODE = {r.creator_id: r.handle.replace("@", "").upper()[:8] + "15" for r in CREATORS.itertuples()}
VIEW_RATE = {"TikTok": 0.38, "Instagram": 0.14, "YouTube": 0.20}
SHOPIFY_PCT, SHOPIFY_FIXED, TIKTOK_PCT = 0.029, 0.30, 0.08


def b_season(d: date) -> float:
    f = {1: 0.82, 2: 0.9, 3: 1.0, 4: 1.0, 5: 1.1, 6: 0.95, 7: 0.92, 8: 0.97, 9: 1.0, 10: 1.05, 11: 1.18, 12: 1.25}[d.month]
    tg = thanksgiving(d.year)
    if tg + timedelta(days=1) <= d <= tg + timedelta(days=4):
        f *= 2.7                                        # Black Friday - Cyber Monday
    md = date(d.year, 5, 1)
    while md.weekday() != 6:
        md += timedelta(days=1)
    md += timedelta(days=7)                             # Mother's Day
    if md - timedelta(days=9) <= d <= md - timedelta(days=2):
        f *= 1.35
    if d.month == 12 and d.day >= 21:
        f *= 0.65
    return f


def promo(d: date) -> tuple[str, float]:
    tg = thanksgiving(d.year)
    if tg + timedelta(days=1) <= d <= tg + timedelta(days=4):
        return "BFCM25", 0.25
    md = date(d.year, 5, 1)
    while md.weekday() != 6:
        md += timedelta(days=1)
    md += timedelta(days=7)
    if md - timedelta(days=9) <= d <= md - timedelta(days=2):
        return "MOM15", 0.15
    return "", 0.0


def product_weights(d: date, focus: str | None = None) -> np.ndarray:
    w = []
    for p in PRODUCTS.itertuples():
        if pd.Timestamp(p.launch_date).date() > d:
            w.append(0.0)
            continue
        x = p.base_weight
        if p.sku == "FW-SPF-01" and d.month in (5, 6, 7, 8):
            x *= 1.8
        if p.sku == "FW-LIP-01" and d >= date(2025, 8, 10):
            x *= 1.9                                   # lip oil becomes a hero product after going viral
        if p.sku == focus:
            x *= 9
        w.append(x)
    w = np.array(w)
    return w / w.sum()


def gen_beauty_brand():
    print("Case B - beauty brand")
    m = MANIFEST["beauty_brand"]
    cr = CREATORS.copy()
    # ---- content: produced -> published -> views ------------------------------
    content = []
    vid = 0
    for c in cr.itertuples():
        s = pd.Timestamp(c.contract_start).date()
        e_ = pd.Timestamp(c.contract_end).date() if c.contract_end else END
        ms = s
        while ms <= min(e_, END):
            n = max(0, int(rng.poisson(c.videos_per_month)))
            n = min(n, c.videos_per_month + 1)
            for _ in range(n):
                vid += 1
                prod = ms + timedelta(days=int(rng.integers(0, 26)))
                if prod > END:
                    continue
                published = rng.random() > 0.085
                pub = prod + timedelta(days=int(rng.integers(2, 9))) if published else None
                if pub and pub > END:
                    pub = None
                    published = False
                med = c.followers * VIEW_RATE[c.platform]
                views = int(med * math.exp(rng.normal(0, 0.85))) if published else 0
                sku = c.focus_sku if rng.random() < 0.7 else rng.choice(PRODUCTS.sku, p=product_weights(prod))
                if pd.Timestamp(PRODUCTS.set_index("sku").loc[sku, "launch_date"]).date() > prod:
                    sku = c.focus_sku if pd.Timestamp(PRODUCTS.set_index("sku").loc[c.focus_sku, "launch_date"]).date() <= prod else "FW-SER-01"
                er = float(np.clip(rng.normal(0.065 if c.platform == "TikTok" else 0.035, 0.015), 0.01, 0.15))
                content.append(dict(video_id=f"VID{vid:05d}", creator_id=c.creator_id, platform=c.platform,
                                    product_sku=sku, produced_date=prod, published_date=pub,
                                    status="Published" if published else "Rejected - not published",
                                    views=views, likes=int(views * er * 0.82), comments=int(views * er * 0.06),
                                    shares=int(views * er * 0.08), saves=int(views * er * 0.04)))
            ms = add_months(ms, 1)
    ct = pd.DataFrame(content)
    # planted viral video
    viral = ct[(ct.creator_id == "CR04") & (ct.status == "Published") & (ct.published_date >= date(2025, 8, 5))].index[0]
    ct.loc[viral, ["views", "likes", "comments", "shares", "saves", "product_sku"]] = [2_400_000, 228_000, 9_100, 31_000, 18_400, "FW-LIP-01"]
    m["viral_video"] = {"video_id": ct.loc[viral, "video_id"], "creator_id": "CR04", "published_date": str(ct.loc[viral, "published_date"]), "views": 2400000}

    # attributed demand per day from published videos (14-day decay)
    fit = dict(zip(cr.creator_id, cr.audience_fit))
    attrib = {}   # date -> list of (creator, sku, expected orders)
    CONV = 0.00058
    for v in ct[ct.status == "Published"].itertuples():
        total = v.views * CONV * fit[v.creator_id]
        weights = np.array([0.5 ** (k / 2.5) for k in range(14)])
        weights /= weights.sum()
        for k in range(14):
            dd = v.published_date + timedelta(days=k)
            if dd <= END:
                attrib.setdefault(dd, []).append((v.creator_id, v.product_sku, total * weights[k]))
    # planted: CR11 code leaked to a coupon site from July 2026 (orders with code, no new content)
    for dd in daterange(date(2026, 7, 6), END):
        attrib.setdefault(dd, []).append(("CR11", None, 4.2))
    m["leaked_code"] = {"creator_id": "CR11", "code": CODE["CR11"], "from": "2026-07-06"}

    # ---- orders -----------------------------------------------------------------
    orders, lines, refunds = [], [], []
    oid = 100000
    prod_idx = PRODUCTS.set_index("sku")
    for d in daterange(START, END):
        months = (d.year - 2024) * 12 + d.month - 1
        base = 31 * (1.031 ** months) * b_season(d) * (1.06 if d.weekday() in (6, 0) else 1.0)
        # halo: viral weeks lift unattributed demand a little too
        if date(2025, 8, 6) <= d <= date(2025, 9, 10):
            base *= 1.25
        n_org = rng.poisson(base)
        jobs = [(None, None)] * n_org
        for (cid, sku, ex) in attrib.get(d, []):
            jobs += [(cid, sku)] * int(rng.poisson(ex))
        tts_share = 0.0 if d < date(2025, 2, 10) else min(0.27, 0.05 + 0.012 * ((d - date(2025, 2, 10)).days / 30))
        promo_code, promo_pct = promo(d)
        for (cid, focus) in jobs:
            oid += 1
            channel = "TikTok Shop" if (rng.random() < tts_share or (cid and CREATORS.set_index("creator_id").loc[cid, "platform"] == "TikTok" and rng.random() < tts_share * 1.6)) else "Website"
            n_lines = rng.choice([1, 2, 3], p=[0.64, 0.26, 0.10])
            skus = list(dict.fromkeys(rng.choice(PRODUCTS.sku, size=n_lines, p=product_weights(d, focus))))
            if focus and focus not in skus and pd.Timestamp(prod_idx.loc[focus, "launch_date"]).date() <= d:
                skus[0] = focus
            subtotal = 0.0
            cogs_f = 1.06 if d >= date(2026, 1, 1) else 1.0
            ol = []
            for s in skus:
                q = 1 if rng.random() < 0.88 else 2
                price = prod_idx.loc[s, "list_price"] * (1.0 if d < date(2025, 9, 1) else (1.05 if s in ("FW-SER-01", "FW-BND-01") else 1.0))
                ol.append(dict(order_id=f"#{oid}", sku=s, quantity=q, unit_price=r2(price), line_gross=r2(price * q),
                               unit_cogs=r2(prod_idx.loc[s, "unit_cogs"] * cogs_f)))
                subtotal += price * q
            code, pct = "", 0.0
            if cid:
                code, pct = CODE[cid], 0.15
            elif promo_code:
                code, pct = promo_code, promo_pct
            elif rng.random() < 0.11:
                code, pct = "WELCOME10", 0.10
            discount = r2(subtotal * pct)
            for l in ol:
                l["line_discount"] = r2(l["line_gross"] * pct)
            net_merch = r2(subtotal - discount)
            ship = 5.95 if (channel == "Website" and net_merch < 45) else 0.0
            tax = r2((net_merch + ship) * 0.071)
            orders.append(dict(order_id=f"#{oid}", order_date=d, channel=channel, customer_id=f"CU{rng.integers(1, 60000):06d}",
                               discount_code=code, attributed_creator_id=cid or "", subtotal=r2(subtotal), discount=discount,
                               shipping=ship, tax=tax, total=r2(net_merch + ship + tax), units=sum(l["quantity"] for l in ol)))
            lines.extend(ol)
            # returns / refunds
            for l in ol:
                if rng.random() < RETURN_RATE[l["sku"]]:
                    rd = d + timedelta(days=int(rng.integers(5, 31)))
                    if rd <= END:
                        refunds.append(dict(refund_id=f"RF{len(refunds) + 1:06d}", order_id=f"#{oid}", refund_date=rd, channel=channel,
                                            sku=l["sku"], quantity=l["quantity"],
                                            refund_amount=r2((l["line_gross"] - l["line_discount"]) * 1.071),
                                            reason=rng.choice(["Skin reaction", "Did not like texture", "Damaged in transit", "Changed mind"],
                                                              p=[.35, .3, .15, .2] if l["sku"] == "FW-SPF-01" else [.15, .3, .25, .3])))
    od = pd.DataFrame(orders)
    ln = pd.DataFrame(lines)
    rf = pd.DataFrame(refunds)
    m["orders"] = int(len(od))

    # ---- payouts / settlements -------------------------------------------------
    web = od[od.channel == "Website"].copy()
    web["fee"] = (web.total * SHOPIFY_PCT + SHOPIFY_FIXED).round(2)
    web["pdate"] = web.order_date.apply(lambda x: x + timedelta(days=2 if x.weekday() < 3 else 4))
    rfw = rf[rf.channel == "Website"].copy()
    rfw["pdate"] = rfw.refund_date.apply(lambda x: x + timedelta(days=2 if x.weekday() < 3 else 4))
    p1 = web.groupby("pdate").agg(charges=("total", "sum"), fees=("fee", "sum"), orders=("order_id", "count"))
    p2 = rfw.groupby("pdate").agg(refunds=("refund_amount", "sum"))
    sp = p1.join(p2, how="outer").fillna(0).reset_index()
    sp = sp[sp.pdate <= END]
    sp["net_payout"] = (sp.charges - sp.fees - sp.refunds).round(2)
    sp["payout_id"] = [f"SP{i + 1:05d}" for i in range(len(sp))]
    sp = sp.rename(columns={"pdate": "payout_date"})[["payout_id", "payout_date", "orders", "charges", "refunds", "fees", "net_payout"]]
    for c in ("charges", "refunds", "fees"):
        sp[c] = sp[c].round(2)
    tt = od[od.channel == "TikTok Shop"].copy()
    tt["period_start"] = tt.order_date.apply(lambda x: x - timedelta(days=(x - date(2025, 2, 10)).days % 14))
    tt["commission"] = (tt.subtotal - tt.discount) * TIKTOK_PCT
    rft = rf[rf.channel == "TikTok Shop"].copy()
    rft["period_start"] = rft.refund_date.apply(lambda x: x - timedelta(days=(x - date(2025, 2, 10)).days % 14))
    s1 = tt.groupby("period_start").agg(gross_sales=("total", "sum"), platform_fees=("commission", "sum"), orders=("order_id", "count"))
    s2 = rft.groupby("period_start").agg(refunds=("refund_amount", "sum"))
    ts = s1.join(s2, how="outer").fillna(0).reset_index()
    ts["period_end"] = ts.period_start.apply(lambda x: x + timedelta(days=13))
    ts["settlement_date"] = ts.period_end.apply(lambda x: x + timedelta(days=8))
    ts["net_settlement"] = (ts.gross_sales - ts.platform_fees - ts.refunds).round(2)
    for c in ("gross_sales", "platform_fees", "refunds"):
        ts[c] = ts[c].round(2)
    ts["status"] = np.where(ts.settlement_date <= END, "Settled", "Pending")
    ts["statement_id"] = [f"TTS{i + 1:04d}" for i in range(len(ts))]

    # ---- creator invoices & payments ------------------------------------------
    rf_by_order = rf.groupby("order_id").refund_amount.sum()
    od["refunded"] = od.order_id.map(rf_by_order).fillna(0.0)
    cinv, cpay = [], []
    ms = START
    while ms <= END:
        me = add_months(ms, 1) - timedelta(days=1)
        for c in cr.itertuples():
            pubs = ct[(ct.creator_id == c.creator_id) & (ct.status == "Published") & (ct.published_date >= ms) & (ct.published_date <= me)]
            att = od[(od.attributed_creator_id == c.creator_id) & (od.order_date >= ms) & (od.order_date <= me)]
            if len(pubs) == 0 and len(att) == 0:
                continue
            if c.fee_per_video == 0 and c.commission_pct == 0:
                continue                                   # gifted creator: product cost only, no invoice
            n_billed, rate = len(pubs), c.fee_per_video
            net_rev = (att.subtotal - att.discount).sum() - (att.refunded / 1.071).sum()
            comm = r2(net_rev * c.commission_pct)
            note = ""
            if c.creator_id == "CR05" and ms == date(2025, 11, 1):
                n_billed += 1; note = "billed_unpublished_video"
            if c.creator_id == "CR03" and ms >= date(2025, 3, 1) and n_billed > 0 and not m.get("_cr03"):
                rate = 2000; note = "rate_above_contract"; m["_cr03"] = True
            if c.creator_id == "CR07" and ms == date(2026, 2, 1):
                comm = r2((att.subtotal - att.discount).sum() * c.commission_pct); note = "commission_on_gross"
            amt = r2(n_billed * rate + comm)
            if amt <= 0:
                continue
            idate = me + timedelta(days=int(rng.integers(1, 6)))
            if idate > END:
                continue                                  # November work is invoiced in December (accrued, not yet billed)
            inv_no = f"{c.creator_id}-{ms.strftime('%Y%m')}"
            cinv.append(dict(creator_invoice_no=inv_no, creator_id=c.creator_id, service_month=ms, invoice_date=idate,
                             videos_billed=n_billed, rate_per_video=rate, commission_billed=comm, invoice_amount=amt, _note=note))
            if c.creator_id == "CR12" and ms == date(2026, 5, 1):
                cinv.append(dict(creator_invoice_no=inv_no + "-B", creator_id=c.creator_id, service_month=ms,
                                 invoice_date=idate + timedelta(days=9), videos_billed=n_billed, rate_per_video=rate,
                                 commission_billed=comm, invoice_amount=amt, _note="duplicate_resubmitted"))
        ms = add_months(ms, 1)
    ci = pd.DataFrame(cinv)
    for r in ci.itertuples():
        pdte = r.invoice_date + timedelta(days=int(rng.integers(10, 20)))
        if r.creator_invoice_no == "CR01-202610":
            continue                                      # approval stuck -> overdue payout
        if pdte <= END:
            cpay.append(dict(payment_date=pdte, creator_id=r.creator_id, creator_invoice_no=r.creator_invoice_no,
                             amount=r.invoice_amount, method=rng.choice(["PayPal", "Wise", "ACH"], p=[.5, .2, .3]),
                             reference=f"CP{len(cpay) + 1:05d}"))
    m.pop("_cr03", None)
    m["creator_invoice_issues"] = ci[ci._note != ""][["creator_invoice_no", "_note"]].rename(columns={"_note": "issue"}).to_dict("records")
    m["creator_overdue_invoice"] = "CR01-202610"

    # ---- subscriptions ---------------------------------------------------------
    subs = pd.DataFrame([
        ("SUB01", "Shopify", "E-commerce platform", "Monthly", "2022-03-01", "", 105.0, 1, 1, "Ops"),
        ("SUB02", "Klaviyo", "Email & SMS marketing", "Monthly", "2022-03-01", "", 150.0, 1, 1, "Marketing"),
        ("SUB03", "Canva Teams", "Design", "Annual", "2023-12-28", "", 300.0, 5, 4, "Marketing"),
        ("SUB04", "CapCut Pro", "Video editing", "Monthly", "2024-02-01", "", 29.97, 3, 3, "Content"),
        ("SUB05", "Later", "Social scheduling", "Monthly", "2023-06-01", "2025-09-15", 80.0, 1, 0, "Content"),
        ("SUB06", "Google Workspace", "Email & docs", "Monthly", "2022-03-01", "", 14.0, 9, 7, "Ops"),
        ("SUB07", "Notion", "Wiki & project mgmt", "Annual", "2024-01-05", "", 480.0, 6, 6, "Ops"),
        ("SUB08", "Gorgias", "Customer support helpdesk", "Monthly", "2023-01-01", "", 60.0, 2, 2, "CX"),
        ("SUB09", "Loox", "Product reviews", "Monthly", "2023-01-01", "", 39.0, 1, 1, "Marketing"),
        ("SUB10", "Triple Pixel Analytics", "Attribution analytics", "Monthly", "2025-03-01", "", 129.0, 1, 1, "Marketing"),
    ], columns=["subscription_id", "vendor", "purpose", "billing_cycle", "start_date", "cancel_date", "base_price",
                "seats_purchased", "seats_active", "owner_team"])
    charges = []
    for s in subs.itertuples():
        sd = pd.Timestamp(s.start_date).date()
        cancel = pd.Timestamp(s.cancel_date).date() if s.cancel_date else None
        d = sd
        while d <= END:
            if d >= START:
                price = s.base_price
                if s.vendor == "Shopify" and d >= date(2025, 6, 1):
                    price = 399.0
                if s.vendor == "Klaviyo":
                    price = 150.0 if d < date(2025, 1, 1) else (400.0 if d < date(2026, 1, 1) else 720.0)
                if s.vendor == "Gorgias" and d >= date(2025, 11, 1):
                    price = 300.0
                if s.vendor == "Google Workspace":
                    price = 14.0 * (6 if d < date(2025, 3, 1) else 9)
                if s.vendor == "Canva Teams" and d.year >= 2025:
                    price = 500.0
                charged_after_cancel = cancel is not None and d > cancel
                if cancel and d > add_months(cancel, 2):
                    break
                charges.append(dict(charge_date=d, subscription_id=s.subscription_id, vendor=s.vendor,
                                    description=f"{s.vendor.upper()} {'ANNUAL' if s.billing_cycle == 'Annual' else 'MONTHLY'} PLAN",
                                    amount=price, card_last4="4417"))
            d = add_months(d, 12 if s.billing_cycle == "Annual" else 1).replace(day=min(sd.day, 28))
    charges.append(dict(charge_date=date(2026, 8, 3), subscription_id="SUB02", vendor="Klaviyo", description="KLAVIYO MONTHLY PLAN",
                        amount=720.0, card_last4="4417"))
    m["subscription_issues"] = {"charged_after_cancel": "Later (2 charges after 2025-09-15)",
                                "duplicate_charge": "Klaviyo 2026-08", "unused_seats": "Google Workspace 2, Canva Teams 1",
                                "renewals_next_45_days": ["Canva Teams 2026-12-28", "Notion 2027-01-05"]}
    sc = pd.DataFrame(charges).sort_values("charge_date")
    subs["next_renewal_date"] = ""
    for i, s in subs.iterrows():
        if s.cancel_date:
            continue
        d = pd.Timestamp(s.start_date).date()
        while d <= END:
            d = add_months(d, 12 if s.billing_cycle == "Annual" else 1).replace(day=min(pd.Timestamp(s.start_date).day, 28))
        subs.loc[i, "next_renewal_date"] = d.isoformat()

    # ---- inventory purchase orders, 3PL invoices, opex --------------------------
    lnx = ln.merge(od[["order_id", "order_date"]], on="order_id")
    lnx["cogs"] = lnx.quantity * lnx.unit_cogs
    lnx["ym"] = lnx.order_date.apply(month_start)
    cogs_m = lnx.groupby("ym").cogs.sum()
    pos, exp = [], []
    ms = START
    while ms <= END:
        nxt = sum(cogs_m.get(add_months(ms, k), cogs_m.iloc[-1]) for k in (1, 2))
        if ms.month == 9:
            nxt *= 1.15
        amt = r2(nxt / 2 * float(rng.uniform(0.95, 1.08)))
        po = f"PO-{ms.strftime('%Y%m')}"
        pos.append(dict(po_number=po, po_date=ms + timedelta(days=4), supplier="Lumina Contract Labs (synthetic)",
                        po_amount=amt, deposit_paid=r2(amt * 0.5), deposit_date=ms + timedelta(days=4),
                        balance_paid=r2(amt * 0.5) if ms + timedelta(days=34) <= END else 0.0,
                        balance_date=(ms + timedelta(days=34)) if ms + timedelta(days=34) <= END else None,
                        received_date=ms + timedelta(days=30)))
        ms = add_months(ms, 1)
    # 3PL monthly invoices
    od["ym"] = od.order_date.apply(month_start)
    tpl = []
    for ym, g in od.groupby("ym"):
        n = len(g); extra_units = int((g.units - 1).clip(lower=0).sum())
        post_rate = r2(5.40 * (1.06 if ym >= date(2025, 7, 1) else 1.0))
        storage = 1200 if ym < date(2025, 1, 1) else (1800 if ym < date(2026, 1, 1) else 2400)
        billed_orders = n + (210 if ym == date(2026, 3, 1) else 0)
        amt = r2(billed_orders * (3.10 + post_rate) + extra_units * 0.45 + storage)
        idate = add_months(ym, 1) + timedelta(days=6)
        tpl.append(dict(tpl_invoice_no=f"3PL-{ym.strftime('%Y%m')}", service_month=ym, invoice_date=idate, orders_billed=billed_orders,
                        extra_units=extra_units, pick_pack_rate=3.10, postage_rate=r2(post_rate), storage_fee=storage, invoice_amount=amt,
                        paid_amount=(r2(amt - 210 * (3.10 + post_rate)) if ym == date(2026, 3, 1) else amt) if idate + timedelta(days=15) <= END else 0.0,
                        paid_date=(idate + timedelta(days=15)) if idate + timedelta(days=15) <= END else None))
    m["tpl_overbilling"] = {"tpl_invoice_no": "3PL-202603", "orders_overbilled": 210}

    def e(d, desc, amt, src="Bank"):
        if START <= d <= END:
            exp.append(dict(txn_date=d.isoformat(), description=desc, amount=-r2(amt), account=src))
    ms = START
    while ms <= END:
        team = 6000 + 5000 + 3600 + (4800 if ms >= date(2025, 3, 1) else 0) + (4200 if ms >= date(2025, 10, 1) else 0) + (3900 if ms >= date(2026, 6, 1) else 0)
        for half in (14, 28):
            e(ms + timedelta(days=half - 1), "GUSTO PAYROLL NET PAY", team / 2 * (1.03 if ms.year == 2026 else 1))
            e(ms + timedelta(days=half - 1), "GUSTO TAX & BENEFITS", team / 2 * 0.16)
        e(ms, "WEWORK STUDIO MEMBERSHIP", 2200 if ms.year < 2026 else 2650)
        e(ms + timedelta(days=3), "HISCOX BUSINESS INSURANCE", 310)
        e(ms + timedelta(days=12), "PILOT BOOKKEEPING", 900 if ms.year < 2026 else 1150)
        meta = 2200 + 900 * ((ms.year - 2024) * 12 + ms.month) / 12
        if ms.month in (11, 12, 5):
            meta *= 1.8
        if date(2025, 4, 1) <= ms <= date(2025, 7, 1):
            meta *= 1.6                                         # overspend vs budget (SPF launch push)
        for k in range(4):
            e(ms + timedelta(days=7 * k + 2), "FACEBK *ADS META PLATFORMS", meta / 4 * float(rng.uniform(0.85, 1.15)), src="Card")
        e(ms + timedelta(days=9), "SENDLE PR BOX SHIPMENTS", 1200 * (1.5 if ms.month in (10, 11) else 1), src="Card")
        e(ms + timedelta(days=15), "UPWORK *FREELANCE VIDEO EDITOR", float(rng.uniform(600, 1400)), src="Card")
        # gifted creator product cost (samples)
        e(ms + timedelta(days=5), "SAMPLES - CREATOR SEEDING KITS", 45 * 6 + 180, src="Inventory")
        ms = add_months(ms, 1)
    for d, desc, amt in [(date(2024, 6, 18), "MARKHAM IP LAW TRADEMARK FILING", 2900.0),
                         (date(2025, 2, 11), "STUDIO NORTH PRODUCT PHOTOSHOOT", 3800.0),
                         (date(2026, 1, 20), "INVENTORY WRITE-OFF EXPIRED SPF LOT 2304", 6400.0),
                         (date(2026, 8, 25), "STRIPE CHARGEBACK FEES", 615.0)]:
        e(d, desc, amt, src="Bank" if "WRITE-OFF" not in desc else "Inventory")
    e(date(2025, 3, 3), "OWNER CAPITAL CONTRIBUTION", -50000.0)
    e(date(2025, 12, 15), "ONLINE TRANSFER TO OWNER DISTRIBUTION", 120000.0)
    e(date(2026, 6, 15), "ONLINE TRANSFER TO OWNER DISTRIBUTION", 100000.0)
    # sales tax: collected on orders, net of refunded tax, remitted monthly via auto-file
    od_tax = od.assign(ym=od.order_date.apply(month_start)).groupby("ym").tax.sum()
    rf_tax = rf.assign(ym=rf.refund_date.apply(month_start)).groupby("ym").refund_amount.sum() * (0.071 / 1.071)
    for ym in od_tax.index:
        e(add_months(ym, 1) + timedelta(days=19), "TAXJAR AUTOFILE SALES TAX REMITTANCE", od_tax[ym] - rf_tax.get(ym, 0.0))

    # outputs
    write(PRODUCTS.drop(columns="base_weight"), "beauty_brand/products.csv")
    write(od.drop(columns=["refunded", "ym"]), "beauty_brand/shopify_tiktok_orders.csv")
    write(ln, "beauty_brand/order_lines.csv")
    write(rf, "beauty_brand/refunds.csv")
    write(sp, "beauty_brand/shopify_payouts.csv")
    write(ts[["statement_id", "period_start", "period_end", "settlement_date", "orders", "gross_sales", "platform_fees", "refunds", "net_settlement", "status"]],
          "beauty_brand/tiktok_shop_settlements.csv")
    crd = cr.drop(columns=["audience_fit"]).copy()
    crd["discount_code"] = crd.creator_id.map(CODE)
    write(crd, "beauty_brand/creators.csv")
    write(ct, "beauty_brand/content_log.csv")
    write(ci.drop(columns="_note"), "beauty_brand/creator_invoices.csv")
    write(pd.DataFrame(cpay), "beauty_brand/creator_payments.csv")
    write(subs, "beauty_brand/subscriptions.csv")
    write(sc, "beauty_brand/subscription_charges.csv")
    write(pd.DataFrame(pos), "beauty_brand/inventory_purchase_orders.csv")
    write(pd.DataFrame(tpl), "beauty_brand/3pl_invoices.csv")
    write(pd.DataFrame(exp).sort_values("txn_date"), "beauty_brand/bank_card_expenses.csv")


def main():
    gen_appliance_repair()
    gen_beauty_brand()
    opening = pd.DataFrame([
        ("AR", "Northpoint Appliance Repair", "2024-01-01", 85000.00, 0.0),
        ("BB", "Fernwell Beauty Co.", "2024-01-01", 120000.00, 60000.00),
    ], columns=["entity_id", "entity_name", "as_of", "opening_cash", "opening_inventory"])
    write(opening, "shared/opening_balances.csv")
    (RAW / "shared" / "scenario_manifest.json").write_text(json.dumps(MANIFEST, indent=2, default=str))
    print("  wrote shared/scenario_manifest.json")


if __name__ == "__main__":
    main()
