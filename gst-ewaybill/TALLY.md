# E-way bills in TallyPrime

**These are Tally's statements, not law.** Read 22 December 2026 from help.tallysolutions.com. All [read] unless marked.

## Setup
[One-time setup](https://help.tallysolutions.com/e-way-bill-one-time-setup/)
1. On the e-way bill portal: Registration > For GSP > add "Tally (India) Private Limited" and create an API user. It is different from the portal login. e-Invoice API credentials also work.
2. F11 > enable GST > **e-Way Bill applicable: Yes**, set Applicable from, the intrastate choice and the threshold limits.
3. The company GSTIN must be filled in under F11 ([FAQ](https://help.tallysolutions.com/faq-e-way-bill-tally/)).
4. Online generation needs a valid TSS; offline JSON export works without it (FAQ).

## Generate from an invoice (online)
[Page](https://help.tallysolutions.com/generate-e-way-bill-online/). Enter the sales voucher and transport details, Ctrl+A, log in. Details: Ctrl+I (More Details) or F12. Separate ship-to: F12 > Provide separate Buyer and Consignee Details. Unregistered consignee: leave the GSTIN blank; it is reported as URP.
Below the limit (Release 2.0+): Ctrl+I > Show More > e-Way Bill Applicability > Generate by Ignoring the Threshold Limit (FAQ).
Saving-time generation is for Sales and Delivery Note; other voucher types use Alt+Z (Exchange) > Send for e-Way Bill (FAQ).

## Part A only, Part B later
No single page covers this; the sequence is assembled. [inferred]
- Part A: give the Transporter ID, set Mode to Not Applicable (FAQ). Without a Transporter ID, Part B is mandatory.
- Part B ([page](https://help.tallysolutions.com/update-e-way-bill-part-b-online/)): e-Way Bill report > select > F7 (Update Part B) > save > Alt+Z > Send for e-Way Bill > S.
- Done on the portal already: Ctrl+F7 (Mark Part B as Updated).

## Cancel
[Page](https://help.tallysolutions.com/cancel-e-way-bill/), labelled Release 7.0. In the voucher: Alt+X (cancel) or Alt+D (delete), then I. To keep the voucher: Ctrl+I > Show More > e-Way Bill Cancellation Details. From the report: F10 (Cancel EWB), then Alt+Z > Send.
Tally: allowed if within 24 hours **or** no Part B. With Part B after 24 hours, cancelling the voucher leaves the e-way bill alive on the portal.
A bill made on the portal cannot be cancelled from Tally.

## Extend
[Page](https://help.tallysolutions.com/extend-e-way-bill-validity/). Report > select > F9 (Extend EWB) > Remaining Distance. Distance link Alt+L from Release 3.0. Extended elsewhere: Ctrl+F9, or F6 (Get EWB Info).

## Consolidated e-way bill
Found on the page for [releases up to 1.1.4](https://help.tallysolutions.com/e-way-bill-in-tallyprime-up-to-release-1-1-4/); check keys on a newer release.
- F12 > Enable consolidated e-Way Bill details.
- Export: select several invoices (Spacebar) > Alt+E > Consolidated e-Way Bill, then upload the JSON on the portal.
- Record a number obtained: select > Alt+B (Update Consolidated Info.).

## JSON export or online
[Offline page](https://help.tallysolutions.com/generate-e-way-bill-offline/): Alt+Z > Send for e-Way Bill > select > X (Offline Export) > E; upload on the portal.
- The QR code appears in Tally only after online generation (FAQ).
- An IRN-linked e-way bill cannot be made offline (FAQ).
- The offline tool needs transport details; for none at all, enter it on the portal (FAQ).

## One invoice, several orders
The [sales order page](https://help.tallysolutions.com/sales-order-tally/) offers an order number per stock item (F12 > Provide Order No. for each Stock Item). No page read says one sales invoice can take several orders. Try it in a sample company.
The reverse case is documented (FAQ): one invoice in several vehicles = one delivery note and e-way bill per vehicle, all tracked on the invoice.

## Where Tally's help disagrees with the law
**The law governs.** Follow the right-hand column.

| Tally says | Law or CBIC says |
|---|---|
| One day per 2000 km ([FAQ](https://help.tallysolutions.com/faq-e-way-bill-tally/)) | 200 km ([Rule 138](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter16/rule138_v1.00.html), sub-rule 10) |
| No Part B if consignor and consignee are under 50 km apart in one State ([FAQ](https://help.tallysolutions.com/faq-e-way-bill-tally/)) | The 50 km is to or from the transporter's place ([Rule 138](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter16/rule138_v1.00.html), sub-rules 3 and 5) |
| No need for an e-way bill per invoice when several ride together ([FAQ](https://help.tallysolutions.com/faq-e-way-bill-tally/)) | One bill per invoice ([CBIC FAQ](https://cbic-gst.gov.in/pdf/18062019-FAQs-EwayBill-Faq.pdf)) |
| Cancel within 24 hours "as long as the goods are not dispatched" ([FAQ](https://help.tallysolutions.com/faq-e-way-bill-tally/)), and any time without Part B ([cancel page](https://help.tallysolutions.com/cancel-e-way-bill/)) | Within 24 hours of generation ([Rule 138](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter16/rule138_v1.00.html), sub-rule 9; [CBIC FAQ](https://cbic-gst.gov.in/pdf/18062019-FAQs-EwayBill-Faq.pdf)). The portal's error text differs: see [REFERENCE.md](REFERENCE.md#cancelling-a-conflict) |
