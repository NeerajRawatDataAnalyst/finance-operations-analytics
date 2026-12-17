// fact_gl: accrual P&L postings, amount signed (revenue +, costs -)
let
    T = fnLoadCsv("fact_gl.csv", {
        {"posting_date", type date}, {"amount", Currency.Type}, {"account_code", type text},
        {"entity_id", type text}, {"location_id", type text}, {"tech_id", type text},
        {"channel", type text}, {"product_sku", type text}, {"creator_id", type text}}),
    // blank dimension keys -> null so relationships treat them as "unassigned"
    Clean = Table.ReplaceValue(T, "", null, Replacer.ReplaceValue, {"location_id", "tech_id", "channel", "product_sku", "creator_id"})
in
    Clean
