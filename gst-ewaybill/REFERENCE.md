# E-way bill reference

Checked 22 December 2026.
Marks: **[read]** the text was opened for this file · **[agent]** read once by a research agent · **[snippet]** search result or summary only · **[inferred]** our reasoning.

Sources:

- **R138** https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter16/rule138_v1.00.html
- **FAQ19** https://cbic-gst.gov.in/pdf/18062019-FAQs-EwayBill-Faq.pdf (June 2019; later rules override it)
- **API** https://web.archive.org/web/20250403054333/https://docs.ewaybillgst.gov.in/apidocs/version1.03/generate-eway-bill.html
- **ERR** https://web.archive.org/web/20240610071803/https://docs.ewaybillgst.gov.in/apidocs/api-error-codes-list.html

## When needed
| Claim | Source | Mark |
|---|---|---|
| Needed where consignment value is "exceeding fifty thousand rupees", also for movement other than supply | R138(1) | [read] |
| Value includes tax and cess; excludes exempt goods billed together with taxable ones | R138(1) Expl. 2 | [read] |
| A bill may be raised voluntarily below the limit | R138(1) proviso | [read] |
| West Bengal: ₹50,000 inside the State from 1 June 2026 | [Delhivery doc](../delhivery-api/docs/common/ewaybill.md) cites the circular | [agent] |

## One or several
| Claim | Source | Mark |
|---|---|---|
| "for each invoice, one EWB has to be generated... Multiple invoices cannot be clubbed to generate one EWB. However after generating all these EWBs, one Consolidated EWB can be prepared for transportation purpose, if goods are going in one vehicle." | FAQ19 | [read] |
| A consolidated e-way bill is "a document containing the multiple e-way bills for multiple consignments being carried in one conveyance" | FAQ19 | [read] |
| Goods sent in lots (SKD/CKD): full invoice first, a delivery challan and an e-way bill for each later lot | Rule 55(5), FAQ19 | [read] |

## Documents
| Claim | Source | Mark |
|---|---|---|
| Carry invoice, bill of supply, delivery challan or bill of entry, with the e-way bill number | FAQ19 | [read] |
| API document types: INV, CHL, BIL, BOE, OTH | API | [read] |
| Document number: at most 16 characters, letters, digits, `/` and `-` | API; Rule 46(b) | [read] |
| Invoice needs an unregistered buyer's name and address when **taxable** value is ₹50,000 or more (not the same test as the e-way bill limit) | Rule 46(e) | [read] |
| A delivery challan replaces the invoice for liquid gas of unknown quantity, job work, movement other than supply, notified cases | Rule 55(1) | [read] |
| So a challan does not fit an ordinary sale. Rule 55(4) covers a supply where the invoice could not be issued at removal | Rule 55(4) | [inferred] |
| Credit note: goods returned, value or tax overcharged, deficiency, some discounts; deadline 30 November after the financial year or the annual return, if earlier | Section 34 | [read] |

- Rule 46: https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter6/rule46_v1.00.html
- Rule 55: https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter6/rule55_v1.00.html
- Section 34: https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/acts/2017_CGST_act/active/chapter7/section34_v1.00.html

## Part A, Part B, validity
| Claim | Source | Mark |
|---|---|---|
| Part-A number usable for 15 days to enter Part B | R138(9) second proviso | [read] |
| No Part B needed up to 50 km inside the State, consignor to transporter or transporter to consignee | R138(3) and (5) provisos | [read] |
| Transporter ID is mandatory for a Part-A Slip; vehicle and transport document blank | API | [read] |
| Error 604: no second e-way bill on the same document number | ERR; API (validation text) | [read] |

Validity and extension: see the [Delhivery doc](../delhivery-api/docs/common/ewaybill.md).

## Cancelling: a conflict
| Says | Source | Mark |
|---|---|---|
| "within twenty four hours of generation" | R138(9); FAQ19 | [read] |
| "within 24 hours from Part B entry" (error 728) | ERR | [read] |
| With no Part B details, cancellation can still go ahead after 24 hours | [Tally](https://help.tallysolutions.com/cancel-e-way-bill/) | [read] |
| 24 hours from generation, Part B or not | vendor blogs | [snippet] |

Only Tally was found saying the later cancel works. Do not rely on it.

## Ship-to GSTIN (API, from 1 August 2026)
Only for bill-to/ship-to cases, where delivery is to a party other than the bill-to party: GSTIN if registered, `URP` if not. Ordinary sales need no separate ship-to GSTIN. Secondary: https://gstzen.in/a/mandatory-bill-to-ship-to-changes-for-e-invoice-e-way-bill-integrations-from-1-august-2026.html [read]

## Unproven
- Rule 138(7) (transporter raises the bill when the total in one vehicle crosses the limit): the rule text is on R138, but it is reported not to be in force (Notification 15/2018). Not confirmed.
- Whether a Part-A Slip can really be cancelled after 24 hours.
- The official GSTN ship-to FAQ (https://tutorial.gst.gov.in/downloads/news/faqs_on_ship_to_field_approved_version.pdf returned 404).
- State limits other than the one above.
- No single Tally page gives a Part-A-only procedure.
- The consolidated e-way bill steps were found only on the Tally page for releases up to 1.1.4.
- No Tally page says one sales invoice can take several orders.
