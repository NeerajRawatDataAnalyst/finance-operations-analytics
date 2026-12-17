Attribute VB_Name = "FinanceDashboardTools"
'==============================================================================
' Finance & Operations Analytics - optional VBA helpers
' Portfolio case study on synthetic data.
'
' STATUS: written for Excel for Windows / Mac, NOT executed in this repository
' (the build environment has no Microsoft Excel). The workbooks work fully
' without these macros; they only automate three repetitive month-end steps.
'
' How to use: open Finance_KPI_Dashboard.xlsx, press Alt+F11, File > Import
' File..., pick this .bas file, then save the workbook as .xlsm.
'==============================================================================
Option Explicit

' 1. Refresh every query / connection, then recalculate.
'    Useful once the Data_* sheets are replaced by Power Query loads
'    (see power-bi/power-query/*.pq - the same M code works in Excel).
Public Sub RefreshAll()
    Application.StatusBar = "Refreshing data..."
    ThisWorkbook.RefreshAll
    Application.CalculateFull
    Application.StatusBar = False
    MsgBox "Refresh complete: " & Format(Now, "yyyy-mm-dd hh:nn"), vbInformation
End Sub

' 2. Export the Dashboard sheet to PDF for the selected entity and month.
'    File name example: KPI_Dashboard_Allentities_Nov-2026.pdf, saved next to the workbook.
Public Sub ExportDashboardPdf()
    Dim ws As Worksheet, entityCode As String, monthText As String, outPath As String
    Set ws = ThisWorkbook.Worksheets("Dashboard")
    entityCode = Replace(CStr(ws.Range("B4").Value), " ", "")   ' e.g. Allentities
    monthText = Replace(CStr(ws.Range("B5").Value), " ", "-")   ' B5 holds text such as "Nov 2026"
    outPath = ThisWorkbook.Path & Application.PathSeparator & _
              "KPI_Dashboard_" & entityCode & "_" & monthText & ".pdf"
    ws.ExportAsFixedFormat Type:=xlTypePDF, Filename:=outPath, _
        Quality:=xlQualityStandard, IncludeDocProperties:=False, OpenAfterPublish:=False
    MsgBox "Saved " & outPath, vbInformation
End Sub

' 3. Produce one PDF per month for the last N closed months (board pack).
Public Sub ExportLastMonths(Optional ByVal n As Long = 3)
    ' B5 is validated against the month list as English text ("mmm yyyy").
    Dim ws As Worksheet, original As Variant, d As Date, i As Long
    Set ws = ThisWorkbook.Worksheets("Dashboard")
    original = ws.Range("B5").Value
    d = CDate("1 " & original)
    For i = n - 1 To 0 Step -1
        ws.Range("B5").Value = Format(DateSerial(Year(d), Month(d) - i, 1), "mmm yyyy")
        Application.Calculate
        ExportDashboardPdf
    Next i
    ws.Range("B5").Value = original
End Sub
