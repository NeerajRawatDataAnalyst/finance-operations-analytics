// fnLoadCsv(fileName, typeMap) - load one CSV from DataFolder with explicit column types.
// typeMap is a list of {columnName, type} pairs. Columns not listed stay as text.
(fileName as text, typeMap as list) as table =>
let
    Source   = Csv.Document(File.Contents(DataFolder & fileName), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, typeMap, "en-US")
in
    Typed
