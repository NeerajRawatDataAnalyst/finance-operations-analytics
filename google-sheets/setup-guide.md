# Google Sheets setup guide

The Google Sheets version is the collaborative, lightweight edition of the same reporting: a
shared tracker that an office manager or bookkeeper can update daily, with the same KPI
definitions as the Excel and Power BI versions. All data is **synthetic**.

There are two ways to use it.

## Option A: open the Excel workbooks in Google Sheets

Upload any file from `excel/` to Google Drive and open it with Google Sheets. The workbooks only
use functions Google Sheets supports (`SUMIFS`, `COUNTIFS`, `INDEX`/`MATCH`, `EDATE`, `IFERROR`,
`TEXT`, `UPPER`), so the formulas, drop-downs and most conditional formatting carry over.
Excel charts are converted by Google and may need restyling. I have not tested the upload in
this repository; please report anything that does not convert.

## Option B: build the tracker from the CSV templates

1. Create a new Google Sheet named `Finance Tracker (synthetic)`.
2. `File > Import > Upload`, choose each CSV in `google-sheets/templates/`, and pick
   **Insert new sheet**. Rename the tabs:

   | CSV | Tab name | Used for |
   |---|---|---|
   | `00_chart_of_accounts.csv` | `COA` | account names and P&L sections |
   | `01_payments_import.csv` | `Payments` | Square / Zelle / Venmo / cash / check receipts |
   | `02_invoice_register.csv` | `Invoices` | Housecall Pro invoices |
   | `03_expense_log.csv` | `Expenses` | categorized bank and card spend |
   | `04_weekly_pnl_data.csv` | `WeeklyData` | weekly P&L postings (both businesses) |
   | `05_job_log.csv` | `Jobs` | job-level profitability |
   | `06_creator_payout_tracker.csv` | `Creators` | creator invoices and payments |
   | `07_subscription_tracker.csv` | `Subscriptions` | SaaS renewals and seats |

3. Add the formulas below. Ranges use open-ended references (`A2:A`) so new rows are picked up
   automatically.

### Payments: duplicate flag and invoice status

`Payments!J1` (header `duplicate_flag`), then in `J2`:

```
=ARRAYFORMULA(IF(C2:C="",,IF(COUNTIF(C2:C,C2:C)>1,"DUPLICATE","")))
```

`Invoices!H1` `applied`, `I1` `balance`, `J1` `status`:

```
H2: =ARRAYFORMULA(IF(A2:A="",,SUMIFS(Payments!E2:E,Payments!I2:I,A2:A)))
I2: =ARRAYFORMULA(IF(A2:A="",,ROUND(G2:G-H2:H,2)))
J2: =ARRAYFORMULA(IF(A2:A="",,IF(I2:I<=0.005,"Paid",IF(H2:H>0,"Partially paid","Unpaid"))))
```

This version applies payments by exact invoice reference only. Payments without a reference
are matched by the Apps Script below (rule 2) or by the Python engine (rules 3 to 5).

### Weekly P&L summary

New tab `Weekly P&L`. Put an entity code in `B1` (`AR` or `BB`) and a week start date in `B2`
(data validation: *List from a range* `WeeklyData!B2:B`).

```
A5: =QUERY(WeeklyData!A2:F,
     "select E, sum(F) where A = '"&B1&"' and B = date '"&TEXT(B2,"yyyy-mm-dd")&"'
      group by E label sum(F) 'This week'", 0)
```

Gross profit and operating profit:

```
Revenue:          =SUMIFS(WeeklyData!F2:F,WeeklyData!A2:A,$B$1,WeeklyData!B2:B,$B$2,WeeklyData!E2:E,"Revenue")
Direct costs:     =-SUMIFS(WeeklyData!F2:F,WeeklyData!A2:A,$B$1,WeeklyData!B2:B,$B$2,WeeklyData!E2:E,"Direct Costs")
Operating exp.:   =-SUMIFS(WeeklyData!F2:F,WeeklyData!A2:A,$B$1,WeeklyData!B2:B,$B$2,WeeklyData!E2:E,"Operating Expenses")
Gross profit:     =Revenue - Direct costs
Operating profit: =Gross profit - Operating exp.
```

A 13-week pivot by section:

```
=QUERY(WeeklyData!A2:F, "select B, sum(F) where A = '"&B1&"' group by B pivot E order by B desc limit 13", 0)
```

### Technician weekly scorecard

```
=QUERY(Jobs!A2:J,
  "select C, count(B), sum(G), sum(H), sum(I), sum(J)
   where A >= date '"&TEXT($B$2,"yyyy-mm-dd")&"' and A < date '"&TEXT($B$2+7,"yyyy-mm-dd")&"'
   group by C label count(B) 'Jobs', sum(G) 'Revenue', sum(H) 'Parts', sum(I) 'Commission', sum(J) 'Gross profit'", 0)
```

### Creator invoice audit

`Creators!M2`:

```
=ARRAYFORMULA(IF(A2:A="",,IF(E2:E>F2:F,"Billed more videos than published",
  IF(G2:G<>H2:H,"Rate differs from contract",IF(COUNTIFS(B2:B,B2:B,C2:C,C2:C)>1,"Duplicate invoice","OK")))))
```

### Subscription renewals

`Subscriptions!J2` days to renewal and `K2` action:

```
J2: =ARRAYFORMULA(IF(A2:A="",,IF(D2:D="","",D2:D-TODAY())))
K2: =ARRAYFORMULA(IF(A2:A="",,IF(I2:I<>"","Cancelled",IF(AND(C2:C="Annual",J2:J<=45),"Renewal decision due",IF(F2:F>G2:G,"Unused seats","")))))
```

(Replace `TODAY()` with `DATE(2026,11,30)` to reproduce the case-study as-of date.)

### Conditional formatting and validation

* `Format > Conditional formatting` on `Invoices!J2:J`: text is `Unpaid` → red fill; `Partially paid` → amber.
* On `Payments!J2:J`: text is `DUPLICATE` → red fill, bold.
* On `Expenses!G2:G` (`needs_review`): `TRUE` → amber fill.
* `Data > Data validation` on `Expenses!F2:F`: *List from a range* `COA!A2:A` so new spend is coded to a valid account.

## Apps Script automation

`google-sheets/apps-script/reconcile.gs` adds a **Finance tools** menu (`Extensions > Apps Script`,
paste the file, save, reload the sheet):

* **Flag duplicate payments** marks repeated transaction ids.
* **Match payments to invoices** applies rule 1 (exact reference) and rule 2 (customer name + amount)
  and writes the matched invoice, rule, applied and unapplied amounts next to each payment.

The script mirrors the first two rules of `python/reconciliation.py`. It is provided as an example
and has not been run as part of this repository's tests, because Apps Script only runs inside
Google Sheets.

## Keeping it current

* Daily: paste new rows from the Square / Venmo / bank exports into `Payments`, run **Flag duplicate payments**, then **Match payments to invoices**.
* Weekly: review `Weekly P&L`, the technician scorecard and unpaid invoices over 30 days.
* Monthly: reconcile `Invoices` balances to the accounting system and review `Creators` and `Subscriptions`.

A live integration (Google Sheets API, Zapier or Power Automate pulling from Square, Housecall Pro
or Shopify) is **not** implemented in this repository; see `docs/automation.md` for the design.
