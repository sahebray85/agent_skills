#!/usr/bin/env bash
# Downloads the official e-way bill texts and prints the passages docs/common/ewaybill.md relies on.
# Needs curl, sed, grep and (for the circular) pdftotext. Reads public pages only.
#   bash ewaybill_sources.sh [new-empty-folder]
set -euo pipefail
dir="${1:-$(mktemp -d)}"
mkdir -p "$dir"
echo "saving to $dir"

get() { # name url
  curl -sSL --compressed --max-time 90 -A "Mozilla/5.0" -o "$dir/$1" -w "$1 HTTP %{http_code} %{size_download} bytes\n" "$2"
}
# Strip tags after joining lines: the CBIC page breaks inside tags, so a line-by-line strip loses sentences.
plain() { tr '\n\r\t' '   ' < "$1" | sed 's/<[^>]*>//g; s/&nbsp;/ /g; s/  */ /g'; }
show() { # file pattern
  grep -oiE ".{0,200}($2).{0,220}" "$1" | head -3 || true
}

get rule138.html "https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter16/rule138_v1.00.html"
get faq.html     "https://web.archive.org/web/20250502063641/https://docs.ewaybillgst.gov.in/html/faq_new.html"
get wb.pdf       "https://web.archive.org/web/20260812112554/https://comtax.wb.gov.in/GST/GST_Trade_Circulars/WBGST_TC_01_2026_20260525.pdf"
# The portal's API manual: the index is only a menu, the rules are in its sub-pages. "id_" asks the archive for the raw page.
api="https://web.archive.org/web/20250325064641id_/https://docs.ewaybillgst.gov.in/apidocs"
get api-generate.html "$api/version1.03/generate-eway-bill.html"
get api-cancel.html   "$api/version1.03/cancel-eway-bill.html"
get api-partb.html    "$api/version1.03/vehicle-number-update.html"
get api-errors.html   "$api/api-error-codes-list.html"

plain "$dir/rule138.html" > "$dir/rule138.txt"
plain "$dir/faq.html" > "$dir/faq.txt"
pdftotext "$dir/wb.pdf" - 2>/dev/null | tr '\n' ' ' | sed 's/  */ /g' > "$dir/wb.txt" || echo "pdftotext missing: circular not read"

for p in "fifteen days" "twenty four hours of generation" "midnight of the day" "handed over to a transporter" \
         "fifty kilomet" "shall not be valid for movement"; do
  echo "## Rule 138: $p"; show "$dir/rule138.txt" "$p"
done
for p in "first entry is made in Part" "14th March" "Part-A Slip is a temporary"; do
  echo "## Portal FAQ: $p"; show "$dir/faq.txt" "$p"
done
for f in api-generate api-cancel api-partb api-errors; do
  plain "$dir/$f.html" > "$dir/$f.txt"
done
echo "## API manual, generate: DIS / regeneration"; show "$dir/api-generate.txt" "new Status DIS|Regeneration of e-waybill"
echo "## API manual, cancel"; show "$dir/api-cancel.txt" "within 24 hours"
echo "## API manual, Part B"; show "$dir/api-partb.txt" "assigned transporter"
echo "## API manual, errors"; show "$dir/api-errors.txt" "24 hours from Part|already generated"
echo "## West Bengal circular: 50,000"; show "$dir/wb.txt" "50,000/-"
