---
name: gst-ewaybill
description: Explains Indian GST e-way bills and the documents around them, including the TallyPrime steps. Use when the user asks about an e-way bill or EWB, a Part-A Slip, Part B, a consolidated e-way bill, a consolidated invoice, clubbed orders in one parcel, a Tally e-way bill, cancelling an e-way bill, a delivery challan or a bill of supply.
---

# gst-ewaybill

Not legal advice. An accountant decides. Sources and marks: [REFERENCE.md](REFERENCE.md). TallyPrime: [TALLY.md](TALLY.md).

## When a bill is needed

- Consignment value **above** ₹50,000. Exactly ₹50,000 is out. Value includes tax; exempt goods billed with taxable ones are left out.
- Below that, you may still raise one.
- Limits inside a State can differ. Check the State.
- Movement that is not a sale (job work, return, transfer) can need one too.

## One bill or several

**One e-way bill per document.** Several invoices cannot be clubbed into one.

| Name | What it is | Is it one bill over several invoices? |
|---|---|---|
| E-way bill | One document number, one bill | No |
| Consolidated e-way bill | A trip sheet listing several e-way bills carried in one vehicle | No. Each bill must exist first |
| Consolidated invoice | One invoice for many supplies or orders | It is one document, so one e-way bill |

So: several orders in one parcel under **one** e-way bill need **one** invoice covering them all. With separate invoices, raise a bill for each.

## Part A and Part B

- Part A: parties, document, goods, value. Part B: vehicle or transport document.
- Part A alone gives a Part-A Slip number. It lapses after 15 days if Part B is not entered.
- Goods may not move by road without Part B. Exception: up to 50 km inside the State between the consignor or consignee and the **transporter's** place.
- With a transporter assigned, the transporter fills Part B.

## Validity and cancelling

- Validity starts at the first Part B entry: one day per 200 km or part (ordinary cargo).
- Extend within 8 hours before or after expiry.
- Cancel within 24 hours. A verified bill cannot be cancelled. A wrong bill cannot be edited: cancel and raise again.
- **Sources conflict** on a Part-A Slip with no Part B: see REFERENCE.md. Cancel within 24 hours of making it to be safe.
- A second live bill on the same document number is refused.

## Common mistakes

| Mistake | Instead |
|---|---|
| Treating a consolidated e-way bill as one bill over several invoices | One bill per invoice, then optionally consolidate |
| Comparing the value before tax with the limit | Add tax |
| "An e-way bill lasts 24 hours" | 24 hours is for cancelling |
| Sending a Part-A Slip as if goods can move | Enter Part B, unless the 50 km case applies |
| Delivery challan for an ordinary sale | Use a tax invoice or bill of supply |
| Document number over 16 characters or with other symbols | Letters, digits, `/` and `-` only |
| Cancelling the voucher in Tally and assuming the portal bill is gone | Check the portal status |

## Links

- [REFERENCE.md](REFERENCE.md): sources, marks, unproven points.
- [TALLY.md](TALLY.md): TallyPrime steps.
- [Delhivery e-way bills](../delhivery-api/docs/common/ewaybill.md): validity history, slip prints, courier booking.
