# Case study B: Fernwell Beauty Co.

> Portfolio case study on **synthetic data**. Fernwell, its products, customers and creators are
> fictional. Shopify, TikTok Shop and the 3PL appear only as export file shapes; there is no live
> connection.

## The business

A direct-to-consumer skincare brand with nine products, selling on its own website (Shopify) and,
from February 2025, on TikTok Shop. Growth depends on 14 content creators paid a flat fee per video,
a commission on orders using their discount code, or both. Orders ship from a third-party
warehouse. The founder manages a growing pile of creator invoices, software subscriptions and
platform payouts in a spreadsheet.

## Questions the founder asks

1. Which products make money after cost, fulfilment, fees and returns?
2. Which creators are worth renewing?
3. Are creator invoices, 3PL bills and subscriptions correct?
4. Why is cash tight when the P&L says we are profitable?
5. Are we on budget this year?

## What was built

| Need | Output |
|---|---|
| Monthly and weekly P&L | `pnl_monthly.csv`, `pnl_weekly.csv`, both Excel P&L workbooks |
| Product contribution | `product_monthly.csv`, Creators & Products sheet, `v_product_direct_pnl` |
| Creator performance | `creator_monthly.csv`: cost, views, attributed orders, revenue and gross profit, ROI |
| Creator invoice audit | Checks each invoice against contract rate, content log and attributed orders |
| 3PL and payout reconciliation | 3PL billed orders vs shipped orders; Shopify payouts vs orders, refunds and fees |
| Subscription monitoring | Charges after cancellation, duplicate charges, renewals due, unused seats |
| Cash vs accrual | `fact_cash.csv` and `balances_monthly.csv` show inventory bought ahead of peaks |

## A note on attribution

Creator results use **code-based, last-touch attribution**: an order counts for a creator when it
uses that creator's discount code. This undercounts creators whose viewers buy without a code and
overcounts when a code leaks to coupon sites. It shows which partnerships pay for themselves on
tracked sales. It does **not** show that a creator caused sales that would not have happened
otherwise. Measuring that needs a holdout or geo test, which is out of scope.

## Findings in the synthetic scenario

Results inside the simulated business, used to show the analysis works. They are not outcomes for
a real brand.

| Finding | Evidence |
|---|---|
| Revenue grew from $868k (2024) to $1.42M (2025) and $1.61M (Jan-Nov 2026); TikTok Shop reached about 29% of merchandise sales in 2026 | `kpi_monthly.csv`, orders |
| 2026 operating profit is $188k against a $302k budget. The budget was set from 2025, which included a one-off viral month (Aug 2025) | Budget vs Actual |
| The SPF product earns 22.5% contribution margin vs about 49% across the range, mainly because of a 9.8% refund rate | Product table |
| Across all creators, $348k of fees and commission produced $421k of attributed gross profit. The spread is wide: @routinewithrae returned +98%, while @skinbyjess (-77%) and @glamgrandma (-37%, $34.5k spent for $21.8k gross profit) did not cover their cost on tracked sales | Creator table |
| @dewyday's code kept being used after the contract ended in Jun 2026 (leaked to coupon sites): about $4.4k of discounts in five months with no new content | Code-without-content check |
| Creator invoices: a rate billed above contract, a fee for an unpublished video, commission charged on gross instead of net, and one duplicate invoice | Creator Audit |
| The 3PL billed 210 more orders than shipped in Mar 2026 | 3PL reconciliation |
| Later was still charged after cancellation, and Klaviyo charged twice in Aug 2026 | Subscription charges |

## Validation

* GL product sales equal order lines; order arithmetic ties (SQL checks 11-12).
* Creator invoice audit totals tie (check 13).
* Monthly balance proof holds every month, including inventory and platform receivables (check 08).
* Tests assert every planted invoice, subscription and 3PL issue is detected.

## What a real implementation would need

* Shopify and TikTok Shop exports or API access, with the payout reports that show fees.
* Creator contracts in a structured table (rate, commission basis, start and end dates).
* A decision on attribution beyond codes (for example adding UTM links and post-purchase surveys).
