# Case study A: Northpoint Appliance Repair

> Portfolio case study on **synthetic data**. Northpoint, its technicians, customers and suppliers
> are fictional. The systems named (Housecall Pro, Square, Zelle, Venmo) are only the shapes of the
> export files; there is no live connection to any of them.

## The business

A three-location appliance repair company in Dallas-Fort Worth. Technicians run jobs booked in
Housecall Pro and collect payment on site by card (Square), Zelle, Venmo, cash or check. Property
managers get net-30 invoices. Parts come from three suppliers on weekly invoices. Technicians are
paid commission every two weeks. The owner gets a spreadsheet from the bookkeeper once a month
and cannot see which technicians, locations or jobs make money.

The full operating model and every planted event are in
[`docs/business-scenarios.md`](../docs/business-scenarios.md).

## Questions the owner asks

1. Did we make money last week, and how does it compare to the week before?
2. Which technicians and locations are profitable after parts and commission?
3. Has every job been paid, and where is the money we are owed?
4. Are suppliers and payroll charging us correctly?
5. Did the new Frisco location pay off?

## What was built

| Need | Output |
|---|---|
| Weekly P&L | `excel/Weekly_PnL_Report.xlsx`: pick a week; revenue, direct costs, operating costs and margin vs prior week, 13-week trend, technician weekly table |
| Payment reconciliation | 5-rule matching engine (`python/reconciliation.py`) across 4 payment sources; `excel/Payment_Reconciliation.xlsx` close pack with AR roll-forward |
| Technician and job profitability | `technician_monthly.csv`, `job_profitability.csv`, Technicians sheet in `Finance_KPI_Dashboard.xlsx` |
| Location P&L | `location_monthly.csv`: direct rent and vehicles, overhead shared by revenue |
| Supplier and payout checks | Supplier invoices vs payments and price book; payouts vs commission earned |
| Google Sheets version | `google-sheets/templates/` and `setup-guide.md` for a team that prefers Sheets |

## How payments are matched

Payment records rarely quote the invoice correctly. The engine applies rules in order and keeps
the rule that matched, so every match can be audited:

| Rule | Logic | Share of payments |
|---|---|---|
| 1 Exact reference | Invoice number found in the reference or memo (voided numbers map to the re-issued "-R" invoice) | 81.4% |
| 2 Name + amount | Payer name matches the customer and the amount equals an open balance | 17.1% |
| 3 Partial / short-pay | Only one open invoice for the customer, or a commercial customer paying 85-99% | small |
| 4 Overpayment | Customer already paid: recorded as a credit and raised as a duplicate payment | small |
| 5 Surname + amount | Family member paid (for example a spouse's Zelle) | about 1% |
| Unmatched | Left for a person, with the amount and source | 18 payments, $4.5k |

Square export duplicates are dropped before matching, and are logged so the totals can be proven:
the Summary sheet shows receipts by source tying to the de-duplicated payment file.

## Findings in the synthetic scenario

These are results inside the simulated business, used to show the analysis works. They are not
outcomes delivered to a real company.

| Finding | Evidence |
|---|---|
| Revenue grew from $1.95M (2024) to $3.45M (Jan-Nov 2026); operating margin from 6.4% to 16.0% | `kpi_monthly.csv`, Dashboard |
| Technician T07 earns about $160 gross profit per job vs about $190 for peers, with 5.7% callbacks and parts at 25.9% of revenue vs about 17.5%: roughly a $68k gap | Technicians sheet, callback alerts |
| Apex raised parts costs 8% in Jan 2026 and the price book was not updated: parts cost rose from 66.9% to 71.2% of list price, about $24.8k of margin in 2026 | Supplier analysis |
| Frisco ran at an 8.2% operating margin in its first six months (2025) and 18.0% in 2026 | `location_monthly.csv` |
| Lone Star Property Group owes about $17.7k and has slowed further since Mar 2026 | AR aging |
| Cedar Ridge HOA short-pays trip charges by 10% on about a third of invoices | Rule 3 short-pay matches |
| Duplicate Apex payment ($1,942.50), a $412.60 supplier overbilling, and a $640 technician overpayment | Exceptions sheet |
| $86.6k of residential invoices written off under the 120-day rule over three years | Invoice status |

## Validation

* Invoice components add up; applied + open = total for every invoice (SQL checks 01-02).
* GL service revenue equals invoiced revenue; job-level gross profit equals the GL (checks 04, 15).
* AR aging equals month-end receivables, and the AR roll-forward in the close pack shows
  RECONCILED for Nov 2026 (check 07, `Payment_Reconciliation.xlsx`).
* Tests assert that every planted event in the scenario is detected.

## What a real implementation would need

* Real exports or API access for each system, and a decision on which system is the source of
  truth for invoice numbers.
* An agreed matching tolerance and write-off policy with the owner and the accountant.
* A review of the overhead allocation used in location P&L. Revenue share is a simple, explainable
  starting point, not the only valid method.
