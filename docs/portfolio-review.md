# Portfolio review (December 2026)

A review of the GitHub profile **NeerajRawatDataAnalyst** done before this project was added: what is
already strong, where the gaps were against finance analytics roles, and recommended changes.
Nothing in the existing repositories was deleted or rewritten as part of this project.

## Repositories reviewed

| Repository | Type | What it shows | Tests | Notes |
|---|---|---|---|---|
| NeerajRawatDataAnalyst (profile README) | Profile | Positioning, flagship table, hands-on links, Tableau and Power BI sections | n/a | Clear structure; strong synthetic-data disclaimer in the footer |
| fabric-modern-data-platform | Flagship | Fabric medallion lakehouse, Real-Time Intelligence, Direct Lake | yes | PBIX is a design spec (stated in README) |
| ai-conversational-bi-platform | Flagship | Text-to-SQL, RAG, MCP tools on DuckDB | yes | |
| manufacturing-analytics-platform | Flagship | OEE, downtime, predictive maintenance | yes | |
| aws-enterprise-data-platform | Flagship | Governed lakehouse on AWS for lending analytics | yes | |
| amazon-seller-intelligence-dashboard | Flagship | Amazon seller profit, PPC, AI analyst pages | no test files found | Only repo with a LICENSE |
| tableau-accounting-finance-analytics | Tableau | GL, trial balance, AR/AP, budget vs actual, close, 13-week cash | yes | Closest overlap with this project (corporate accounting) |
| tableau-healthcare-analytics | Tableau | LOS, readmissions, census | yes | |
| finance-kpi-dashboard | Power BI | Signed P&L model, P&L matrix, working capital | no | No PBIX and no statement that it is absent |
| sales-performance-dashboard | Power BI | Time intelligence, targets, RLS | no | Same PBIX note |
| hr-attrition-analysis | Power BI | Semi-additive headcount, driver analysis | no | Same PBIX note |
| supply-chain-analytics | Power BI | Supplier scorecards, inventory health | no | Same PBIX note |

The hands-on account (RawatNeeraj005) was reviewed through the profile README links only. Its
`financial-performance-analytics` repo (P&L, like-for-like YoY, revenue forecast) also overlaps
with finance reporting.

## Gaps found against the three target roles

| Gap | Before | After this project |
|---|---|---|
| Excel workbooks | None in the portfolio | Three formula-driven workbooks with selectors, validation, conditional formatting, charts |
| Google Sheets | None | Templates, formulas, Apps Script |
| Multi-source payment reconciliation | Not shown | 4 payment sources, 5 matching rules, AR roll-forward |
| Small-business operational profitability (technician, job, location, creator, product) | Not shown | Built |
| Weekly P&L | Monthly only | Weekly with proration, tied to monthly |
| Creator / influencer economics | Not shown | Creator ROI with honest attribution caveat |
| Subscription and vendor invoice audits | Partly (AP duplicates in Tableau repo) | Creator, 3PL, supplier, subscription audits |

## How the new project avoids duplication

* **tableau-accounting-finance-analytics** covers corporate accounting (trial balance, AP, close in
  Tableau). The new repo covers operational finance for small businesses, where data starts in
  payment apps and spreadsheets, and delivers in Excel and Sheets.
* **finance-kpi-dashboard** is a Power BI modelling showcase. The new repo is a full pipeline from
  messy exports to reconciled numbers.
* The profile should describe the new repo in those terms so a reviewer sees range, not repetition.

## Recommendations

**Profile README**

1. Add the new repo to the Flagship table with one line on what makes it different (reconciliation
   from raw payment exports, Excel and Sheets delivery), plus two screenshots.
2. Keep the headline broad (Data & Analytics Architect). The finance project is one flagship among
   six, so the profile stays positioned across BI, data engineering and AI.
3. Shorten the three-line headline to one line plus one tagline. Three stacked titles read as
   keyword lists to a hiring manager.

**Repositories**

4. In the four Power BI repos, add one sentence saying whether a PBIX is included, as the Fabric
   repo already does.
5. Add a LICENSE (MIT is common for portfolio code) to repos other than the Amazon one.
6. Add GitHub topics to each repo (for example `power-bi`, `dax`, `excel`, `financial-reporting`,
   `reconciliation`) so they surface in search. Topics could not be read or set from this session.
7. Add a "Tests" badge or line to the four Power BI repos only if tests are added; do not add a
   badge without a test suite.

**Pinned repositories (six slots), recommended order**

1. fabric-modern-data-platform: strongest platform signal
2. ai-conversational-bi-platform: AI and BI together
3. **finance-operations-analytics**: finance, Excel and reconciliation depth
4. amazon-seller-intelligence-dashboard: e-commerce analytics with AI
5. manufacturing-analytics-platform: operations analytics
6. aws-enterprise-data-platform: multi-cloud range

Swap slot 6 for tableau-accounting-finance-analytics when applying mainly to finance roles.
Pinning has to be done by the account owner on the profile page (Customize your pins).
