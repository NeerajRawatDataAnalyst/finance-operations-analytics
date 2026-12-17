# Business scenarios behind the synthetic data

The data was not generated as random numbers. Each business was designed first, as an operating
model with prices, costs, staff, seasonality and events, and `python/generate_data.py` then
simulates that model day by day from **1 Jan 2024 to 30 Nov 2026** (35 closed months). The source
files it writes look like real exports from the systems each business would use.

**Everything here is synthetic.** Company names, people, creators, customers and amounts are
fictional. The scenario list below is also written to `data/raw/shared/scenario_manifest.json`,
and the tests check that the reconciliation finds every planted issue.

---

## Case A: Northpoint Appliance Repair (Dallas-Fort Worth)

**Operating model**

| Driver | Assumption |
|---|---|
| Locations | North Dallas and Fort Worth (open before 2024); **Frisco opens 1 Jul 2025** |
| Technicians | 5 at the start, 10 active by Nov 2026 (12 over the period; one leaves in Mar 2025) |
| Capacity | about 3.0 to 3.6 jobs per technician per working day; Saturdays at 60%; closed Sundays and 4 holidays |
| New hires | productivity ramps from 50% to 100% over about 10 weeks |
| New market | Frisco demand starts at about 52% of capacity and builds over about 8 months |
| Job mix | repair 77%, diagnostic only (customer declines) 18%, maintenance 4.5%, plus warranty callbacks |
| Pricing | service call $89, **raised to $99 on 1 Apr 2025**; labour by appliance; **labour +5% from Jan 2026**; parts billed from a price book at 1.6x base cost |
| Discounts | 8% of repairs get 10% senior/military discount on labour; 5% use a $25 mailer coupon |
| Seasonality | refrigerator failures peak Jun-Aug; oven repairs rise in Nov-Dec; February is the slowest month |
| Customers | residential (88% of jobs, about 18% repeat) and 14 property-management accounts on net 30 |
| Technician pay | commission of 35% to 42% on labour + service fee (none on callbacks), paid bi-weekly |
| Sales tax | 8.25% on parts only, remitted monthly |
| Overheads | rent per location, fleet leases and fuel per technician, insurance, dispatch/CSR team that grows with technicians, office manager and general manager, Google Local Services and Yelp ads, quarterly mailers, software, bookkeeping |

**Payment behaviour**

* Card via Square (about 58% early, falling as Zelle grows), Zelle (13% rising to 23%), Venmo, cash, check.
* 88% of residential invoices are paid on the day; about 9% within 10 days.
* 1.6% pay part now and part later; 20% of those never pay the rest.
* 1.2% never pay and are written off after 120 days.
* About 0.3% of customers pay twice by mistake (card and Zelle).
* About 0.9% of card payments are later disputed and partially or fully refunded.
* Property managers pay in 12 to 48 days, except: **Lone Star Property Group** pays in 55 to 130
  days and from Mar 2026 stops paying about half its invoices; **Cedar Ridge HOA Services**
  short-pays about a third of its invoices by 10% (disputed trip charges).
* Square exports contain exact duplicate rows (an export glitch). Zelle memos often have no
  invoice number, and about 15% of Zelle payments come from a family member, not the customer.
* 18 invoices are voided and re-issued; some customers pay quoting the voided number.

**Planted events and errors**

| Date | Event | Expected finding |
|---|---|---|
| Sep 2024 onward | Technician T07 (Tyler Grant) has about 3x the callback rate and uses about 38% more parts | low gross profit per job, callback alerts |
| Oct 2024 | Water damage at the Fort Worth shop, $2,750 | high-value expense |
| Mar 2025 | Commercial auto insurance +12% | expense trend |
| Jun 2025 | Frisco build-out $18,500 and van wraps $3,400 (planned in budget) | one-off costs |
| Aug 2025 | Van transmission repair $4,800 | high-value expense |
| Oct 2025 | An Apex Appliance Parts invoice is paid twice ($1,942.50) | duplicate supplier payment |
| Nov 2025 | Payroll keys a job twice: T04 overpaid $640 | payout variance |
| Jan 2026 | **Apex raises parts prices 8%**; the customer price book is not updated | margin compression on parts |
| Feb 2026 | Tools stolen from a van, $3,200 | high-value expense |
| Mar 2026 | Housecall Pro charges the subscription twice; refunded in April | duplicate vendor charge |
| Jun 2026 | PartsHub bills a $412.60 part that was never used on a job; AP short-pays and disputes it | supplier invoice variance |
| Sep 2026 | State late-filing penalty $640 | expense exception |
| Throughout | 6 unidentified Zelle deposits; 5 cash deposits short of the technician's cash log | unmatched receipts, cash shortages |

---

## Case B: Fernwell Beauty Co. (DTC skincare)

**Operating model**

| Driver | Assumption |
|---|---|
| Products | 9 SKUs from $18 lip oil to a $79 bundle; eye cream launches Mar 2025, body oil Apr 2026 |
| Channels | own website (Shopify Payments 2.9% + $0.30) and **TikTok Shop from Feb 2025** (8% platform fee assumption), growing to about a third of orders |
| Demand | baseline grows about 3.1% a month; seasonality with Mother's Day and **Black Friday-Cyber Monday (2.7x)**; January dip |
| Promotions | creator codes 15% off, BFCM 25%, Mother's Day 15%, WELCOME10 for some first orders |
| Shipping | $5.95 on website orders under $45, otherwise free |
| Returns | 2% to 4% for most products; **SPF 40 at 9.5%** (skin reactions, texture) |
| COGS | unit costs from a contract manufacturer, **+6% from Jan 2026** |
| Inventory | monthly purchase orders for about two months of demand, 50% deposit and 50% on delivery, a larger order before BFCM |
| Fulfilment | 3PL at $3.10 pick/pack + postage (+6% from Jul 2025) + storage |
| Team | founder, operations manager, CX, content manager (Mar 2025), growth hire (Oct 2025), designer (Jun 2026) |
| Creators | 14 over the period, nano to mid tier; pay models: flat fee per video, fee + commission, or gifted product |

**Creator model**

* Each creator has a contract (videos per month, fee, commission %), a platform and a focus product.
* About 8.5% of produced videos are rejected and never published.
* Views depend on followers and platform; engagement on platform.
* Attributed orders come from the creator's discount code over the 14 days after a video, scaled
  by an *audience fit* factor that is **hidden from the analytics** (the reporting only sees results).
* Commission is paid on attributed revenue net of refunds.

**Planted events and errors**

| Date | Event | Expected finding |
|---|---|---|
| Mar 2025 | @dermdaniel invoices $2,000 per video against an $1,800 contract | creator invoice audit |
| Apr-Jul 2025 | Meta ads overspend during the SPF push | budget variance |
| Jun 2025 | @skinbyjess contract ends after poor results | negative creator ROI |
| **Aug 2025** | **@lipsbyluna's lip-oil video goes viral (2.4M views)**; lip oil becomes a hero product | revenue spike; FY2026 budget built on an outlier month |
| Sep 2025 | Later (scheduling tool) cancelled, but charged twice more | charged after cancellation |
| Sep 2025 | @glamgrandma (400k followers) signed at $1,500 per video; low audience fit | high cost, negative ROI |
| Nov 2025 | @cleanbeautykai bills for a video that was rejected | billed unpublished video |
| Jan 2026 | Expired SPF lot written off, $6,400 | inventory write-off |
| Feb 2026 | @routinewithrae calculates commission before refunds | commission variance |
| Mar 2026 | 3PL bills 210 more orders than were shipped | 3PL invoice variance |
| May 2026 | @glamgrandma submits the same invoice twice under a new number, and both are paid | duplicate creator invoice |
| Jul 2026 onward | @dewyday's contract ended in June but the code leaked to coupon sites | code used with no recent content |
| Aug 2026 | Klaviyo charges twice | duplicate subscription charge |
| Oct 2026 | @glowwithmaya's invoice stuck in approval | overdue creator payout |
| Dec 2026 / Jan 2027 | Canva and Notion annual renewals; unused Google Workspace and Canva seats | renewal and seat alerts |

---

## What the data deliberately does not do

* No interest, depreciation, loans or income tax: the P&L stops at operating profit.
* Sales tax is collected and remitted; it is never revenue.
* Inventory for the beauty brand is tracked at cost in total, not by SKU.
* Attribution is code-based only; organic halo (for example the extra unattributed demand during
  the viral weeks) is simulated but, as in real life, invisible to the code-based metric.
