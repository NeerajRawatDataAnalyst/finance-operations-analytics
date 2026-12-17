// Example: cleaning a raw Square export directly in Power Query (the same rules as python/data_processing.py).
// Requires a second text parameter RawFolder pointing at data\raw\ (same pattern as DataFolder).
// Shows the transformation logic for analysts who prefer Power Query over Python.
let
    Source   = Csv.Document(File.Contents(RawFolder & "appliance_repair\square_transactions.csv"), [Delimiter = ",", Encoding = 65001]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // "$1,234.56" / "-$12.00" -> number
    ToNumber = (t as text) as number => Number.From(Text.Remove(t, {"$", ","}), "en-US"),
    Amounts  = Table.TransformColumns(Promoted, {{"Gross Sales", ToNumber, type number}, {"Fees", each -ToNumber(_), type number}, {"Net Total", ToNumber, type number}}),
    Dates    = Table.TransformColumns(Amounts, {{"Date", each Date.FromText(_, [Format = "MM/dd/yyyy", Culture = "en-US"]), type date}}),
    // duplicate export rows: keep the first occurrence of each Transaction ID
    Indexed  = Table.AddIndexColumn(Dates, "row", 1, 1),
    Dedup    = Table.Distinct(Indexed, {"Transaction ID"}),
    // invoice reference from the free-text description
    WithRef  = Table.AddColumn(Dedup, "invoice_ref", each
                  let p = Text.PositionOf([Description], "HCP-") in
                  if p < 0 then null else Text.Middle([Description], p, 9), type text)
in
    WithRef
