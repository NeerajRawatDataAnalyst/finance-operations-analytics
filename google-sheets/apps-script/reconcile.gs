/**
 * Finance tools for the Google Sheets version of the reconciliation (synthetic data).
 *
 * Adds a "Finance tools" menu with:
 *   - Flag duplicate payments   : marks repeated source_txn_id values on the Payments tab
 *   - Match payments to invoices: rule 1 exact invoice reference, rule 2 customer name + amount
 *                                  (rules 3-5 of the Python engine are intentionally left to Python)
 *
 * Expected tabs (import the CSVs in google-sheets/templates/):
 *   Payments  <- 01_payments_import.csv   (A txn_date ... I invoice_ref)
 *   Invoices  <- 02_invoice_register.csv  (A invoice_number ... G invoice_total)
 *
 * Status: written to mirror python/reconciliation.py rules 1-2. It has not been executed
 * as part of this repository's automated tests (Apps Script runs only inside Google Sheets).
 */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Finance tools')
    .addItem('Flag duplicate payments', 'flagDuplicatePayments')
    .addItem('Match payments to invoices', 'matchPayments')
    .addToUi();
}

function flagDuplicatePayments() {
  const sh = SpreadsheetApp.getActive().getSheetByName('Payments');
  const values = sh.getDataRange().getValues();
  const seen = {};
  const out = [['duplicate_flag']];
  for (let i = 1; i < values.length; i++) {
    const id = values[i][2];                       // source_txn_id
    out.push([seen[id] ? 'DUPLICATE - exclude' : '']);
    seen[id] = true;
  }
  sh.getRange(1, 10, out.length, 1).setValues(out);
}

function matchPayments() {
  const ss = SpreadsheetApp.getActive();
  const inv = ss.getSheetByName('Invoices').getDataRange().getValues();
  const pay = ss.getSheetByName('Payments').getDataRange().getValues();
  const open = {}, byNameAmount = {};
  for (let i = 1; i < inv.length; i++) {
    const num = inv[i][0], name = String(inv[i][2]).toUpperCase().trim(), total = Number(inv[i][6]);
    open[num] = total;
    const key = name + '|' + total.toFixed(2);
    (byNameAmount[key] = byNameAmount[key] || []).push(num);
  }
  const out = [['matched_invoice', 'match_rule', 'applied', 'unapplied']];
  for (let i = 1; i < pay.length; i++) {
    const amt = Number(pay[i][4]), ref = String(pay[i][8] || ''), payer = String(pay[i][3]).toUpperCase().trim();
    if (pay[i][9] === 'DUPLICATE - exclude') { out.push(['', 'duplicate', 0, 0]); continue; }
    let inv_no = '', rule = 'unmatched';
    if (ref && open.hasOwnProperty(ref)) { inv_no = ref; rule = '1 exact reference'; }
    else {
      const cands = (byNameAmount[payer + '|' + amt.toFixed(2)] || []).filter(n => open[n] > 0.005);
      if (cands.length) { inv_no = cands[0]; rule = '2 name + amount'; }
    }
    if (!inv_no) { out.push(['', rule, 0, amt]); continue; }
    const applied = Math.min(amt, Math.max(open[inv_no], 0));
    open[inv_no] = Math.round((open[inv_no] - applied) * 100) / 100;
    out.push([inv_no, rule, applied, Math.round((amt - applied) * 100) / 100]);
  }
  ss.getSheetByName('Payments').getRange(1, 11, out.length, 4).setValues(out);
}
