"""Generate the FICTIONAL Day 3 sample documents and images.

Run once from the code/ folder:   python -m scripts.make_samples
Output:                           data/samples/*.pdf, *.png

Every company, person, address and number below is invented for training.
The files are already in the course zip; re-run this only if you delete them
or want to change the data. Needs: pymupdf, pillow (both in requirements.txt).
"""
from __future__ import annotations

import io
from pathlib import Path

import pymupdf  # PyMuPDF. AGPL licence: fine for training; check licensing before shipping it in a product.
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "samples"
OUT.mkdir(parents=True, exist_ok=True)

CSS = """
body { font-family: sans-serif; font-size: 10.5pt; color: #1a1a1a; }
h1 { font-size: 17pt; margin: 0 0 6pt 0; } h2 { font-size: 12.5pt; margin: 12pt 0 4pt 0; }
table { border-collapse: collapse; width: 100%; margin-top: 6pt; }
th, td { border: 0.6pt solid #888; padding: 3pt 5pt; text-align: left; }
th { background: #e8edf3; } .r { text-align: right; } .small { font-size: 8.5pt; color: #555; }
"""


def pdf(name: str, pages: list[str], title: str) -> Path:
    """Write one PDF; each list item is the HTML for one A4 page."""
    doc = pymupdf.open()
    for i, html in enumerate(pages, 1):
        page = doc.new_page(width=595, height=842)  # A4 in points
        page.insert_htmlbox(pymupdf.Rect(50, 50, 545, 800), html, css=CSS)
        page.insert_text((50, 822), f"{title} - page {i} of {len(pages)}", fontsize=8, color=(0.4, 0.4, 0.4))
    doc.set_metadata({"title": title, "author": "Claude Day 3 training (fictional data)"})
    path = OUT / name
    doc.save(path)
    doc.close()
    return path


# ----------------------------------------------------------------- 1. invoice
INVOICE_HTML = """
<h1>INVOICE</h1>
<p><b>Northgate Packaging Supplies Ltd</b><br>Unit 7, Riverside Trade Park, Leeds LS10 1AB<br>
VAT reg. GB 000 1111 22 &nbsp;|&nbsp; accounts@northgate-packaging.example</p>
<table><tr><th>Invoice number</th><td>INV-2026-0412</td><th>Invoice date</th><td>28 November 2026</td></tr>
<tr><th>Customer PO</th><td>PO-88213</td><th>Payment due</th><td>28 December 2026 (30 days)</td></tr></table>
<h2>Bill to</h2>
<p>Aster Freight Ltd - Accounts Payable<br>Attn: Priya Nair, Procurement Manager<br>
14 Canal Street, Manchester M1 3HE<br>accounts.payable@aster.example &nbsp;|&nbsp; Customer ID: CUST-0457</p>
<h2>Items</h2>
<table><tr><th>Description</th><th class="r">Qty</th><th class="r">Unit price (GBP)</th><th class="r">Amount (GBP)</th></tr>
<tr><td>Pallet stretch wrap, 500 mm x 300 m</td><td class="r">50</td><td class="r">18.40</td><td class="r">920.00</td></tr>
<tr><td>Corrugated boxes, large (600x400x400)</td><td class="r">400</td><td class="r">1.35</td><td class="r">540.00</td></tr>
<tr><td>Thermal shipping labels, 100x150 (pack of 500)</td><td class="r">20</td><td class="r">12.50</td><td class="r">250.00</td></tr>
<tr><td>Delivery charge</td><td class="r">1</td><td class="r">45.00</td><td class="r">45.00</td></tr>
<tr><td colspan="3" class="r"><b>Subtotal</b></td><td class="r">1,755.00</td></tr>
<tr><td colspan="3" class="r"><b>VAT at 20%</b></td><td class="r">351.00</td></tr>
<tr><td colspan="3" class="r"><b>Total due</b></td><td class="r"><b>2,106.00</b></td></tr></table>
<h2>Payment terms</h2>
<p>Payment by bank transfer within 30 days of the invoice date. Late payments may incur
interest under the Late Payment of Commercial Debts (Interest) Act 1998.
Bank details are provided separately on request.</p>
<p class="small">Fictional document generated for Claude developer training.</p>
"""

# ----------------------------------------------------------------- 2. contract
CONTRACT_PAGES = [
    """<h1>Master Services Agreement</h1>
<p><b>Agreement reference:</b> MSA-2026-031<br><b>Date of signature:</b> 9 December 2026</p>
<p><b>Between:</b> Aster Freight Ltd, 14 Canal Street, Manchester M1 3HE ("the Customer") and
BrightWave Analytics Ltd, 2 Harbour Way, Bristol BS1 5TT ("the Supplier").</p>
<h2>1. Services</h2><p>1.1 The Supplier will provide route-optimisation analytics, a monthly performance
report and second-line support as described in Schedule 1.</p>
<p>1.2 Support hours are 08:00-18:00 UK time, Monday to Friday, excluding UK bank holidays.</p>
<h2>2. Term</h2><p>2.1 This Agreement starts on <b>1 January 2027</b> (the "Effective Date") and continues for an
initial term of <b>24 months</b>, ending on 31 December 2028.</p>
<p>2.2 After the initial term the Agreement renews automatically for successive 12-month periods unless
either party gives at least <b>90 days'</b> written notice before the end of the then-current term.</p>
<h2>3. Fees and payment</h2><p>3.1 The Customer will pay a fixed fee of <b>GBP 8,500 per month</b>, invoiced monthly in arrears.</p>
<p>3.2 Invoices are payable within 30 days of receipt.</p>
<p>3.3 The Supplier may review the fees once a year, effective 1 January, by no more than the UK
Consumer Prices Index plus 2 percentage points, with 60 days' written notice.</p>""",
    """<h2>4. Service levels</h2><p>4.1 Platform availability of 99.5% per calendar month.</p>
<p>4.2 Priority 1 incidents: response within 1 hour, resolution target 8 hours.</p>
<p>4.3 If availability falls below 99.5% in any month the Customer receives a service credit of 5% of
that month's fee for each full 0.5% below target, capped at 25%.</p>
<h2>5. Data protection</h2><p>5.1 The Supplier acts as processor. Personal data is processed only in the UK or EEA.</p>
<p>5.2 The Supplier will notify the Customer of a personal data breach without undue delay and in any
case within <b>24 hours</b> of becoming aware of it.</p>
<h2>6. Termination</h2><p>6.1 Either party may terminate for material breach not remedied within 30 days of written notice.</p>
<p>6.2 From <b>1 July 2027</b> the Customer may terminate for convenience on <b>60 days'</b> written notice.</p>
<p>6.3 On termination the Supplier will return all Customer data within 30 days and then delete it.</p>
<h2>7. Liability</h2><p>7.1 Each party's total liability in any contract year is capped at the fees paid in the
previous 12 months, except for liability that cannot be limited by law.</p>
<h2>8. Governing law</h2><p>8.1 This Agreement is governed by the laws of England and Wales.</p>
<p><b>Signed</b> for Aster Freight Ltd: Daniel Okafor, Operations Director<br>
<b>Signed</b> for BrightWave Analytics Ltd: Hannah Lowe, Managing Director</p>
<p class="small">Fictional document generated for Claude developer training.</p>""",
]

# ----------------------------------------------------------------- 3. training proposal
PROPOSAL_PAGES = [
    """<h1>Proposal: Applied AI Skills Programme</h1>
<p><b>Prepared for:</b> Aster Freight Ltd (Learning &amp; Development)<br><b>Prepared by:</b> BluePeak Learning Ltd<br>
<b>Proposal ID:</b> BPL-PR-2611 &nbsp;|&nbsp; <b>Date:</b> 2 December 2026 &nbsp;|&nbsp; <b>Valid until:</b> 31 January 2027</p>
<h2>1. Background</h2><p>Aster Freight wants operations analysts and software developers to use generative AI safely
and productively, in line with its AI usage policy (POL-003).</p>
<h2>2. Training requirements (from the client brief)</h2>
<ul><li>Audience: 36 participants (24 operations analysts, 12 software developers)</li>
<li>Delivery: three cohorts of 12, on site at the Manchester office</li>
<li>Duration: 2 days per cohort, 09:30-16:30</li>
<li>Developers need hands-on Python labs; analysts need no-code exercises</li>
<li>All materials must meet WCAG 2.2 AA accessibility guidelines</li>
<li>All cohorts complete by <b>31 March 2027</b></li>
<li>Pre- and post-course skills assessment with a report to L&amp;D</li></ul>
<h2>3. Proposed schedule</h2>
<table><tr><th>Cohort</th><th>Audience</th><th>Dates</th></tr>
<tr><td>1</td><td>Software developers</td><td>2-3 February 2027</td></tr>
<tr><td>2</td><td>Operations analysts</td><td>23-24 February 2027</td></tr>
<tr><td>3</td><td>Operations analysts</td><td>16-17 March 2027</td></tr></table>""",
    """<h2>4. Investment</h2>
<table><tr><th>Item</th><th class="r">GBP</th></tr>
<tr><td>Delivery: 6 trainer days at 3,600</td><td class="r">21,600</td></tr>
<tr><td>Course design and accessibility review</td><td class="r">4,200</td></tr>
<tr><td>Skills assessment and reporting</td><td class="r">1,800</td></tr>
<tr><td><b>Total (excluding VAT)</b></td><td class="r"><b>27,600</b></td></tr></table>
<h2>5. Assumptions</h2><ul><li>Aster provides a room, projector and laptops with Python 3.10+ for developers.</li>
<li>Trainer travel is included. Dates can move once without charge with 10 working days' notice.</li></ul>
<h2>6. Next steps</h2><p>Confirm the cohort dates by 15 January 2027. Contact: Leo Marsh, Account Director,
leo.marsh@bluepeak.example.</p>
<p class="small">Fictional document generated for Claude developer training.</p>""",
]

# ----------------------------------------------------------------- 4. new starter form (employee info)
EMPLOYEE_HTML = """
<h1>New Starter Form</h1><p class="small">HR use only - Aster Freight Ltd - form HR-NS-04</p>
<table><tr><th>Full name</th><td>Amira Haddad</td><th>Employee ID</th><td>AF-10388</td></tr>
<tr><th>Job title</th><td>Data Analyst</td><th>Department</th><td>Operations Analytics</td></tr>
<tr><th>Line manager</th><td>Tom Reilly</td><th>Location</th><td>Manchester (hybrid)</td></tr>
<tr><th>Start date</th><td>12 January 2027</td><th>Contract</th><td>Permanent, full time</td></tr>
<tr><th>Probation</th><td>6 months</td><th>Work email</th><td>amira.haddad@aster.example</td></tr></table>
<h2>Equipment and access</h2>
<ul><li>Laptop: standard analyst build</li><li>Systems: WMS (read only), Finance ERP (reports), HR portal</li>
<li>Training: information security induction in week 1; AI usage policy (POL-003) acknowledgement</li></ul>
<h2>Approvals</h2><p>Approved by: Tom Reilly (manager), 1 December 2026; HR: S. Patel, 2 December 2026.</p>
<p class="small">Fictional document generated for Claude developer training.</p>
"""

# ----------------------------------------------------------------- 5. technical documentation
TECH_PAGES = [
    """<h1>StackRoute WMS - REST API Guide (v2)</h1>
<p>Audience: integration developers. Base URL: <b>https://api.stackroute.example/v2</b></p>
<h2>1. Authentication</h2><p>Every request needs an OAuth 2.0 bearer token from <b>POST /oauth/token</b>
(client-credentials grant). Tokens expire after 3600 seconds. Never embed client secrets in front-end code.</p>
<h2>2. Endpoints</h2>
<table><tr><th>Method</th><th>Path</th><th>Purpose</th></tr>
<tr><td>GET</td><td>/orders/{id}</td><td>Get one outbound order</td></tr>
<tr><td>GET</td><td>/orders?status=</td><td>List orders by status (paginated, 100 per page)</td></tr>
<tr><td>POST</td><td>/orders/{id}/dispatch</td><td>Mark an order dispatched (idempotency key required)</td></tr>
<tr><td>GET</td><td>/stock/{sku}</td><td>Stock on hand for one SKU, by warehouse</td></tr></table>
<h2>3. Rate limits</h2><p>600 requests per minute per client. Exceeding it returns <b>HTTP 429</b> with a
<b>Retry-After</b> header in seconds. Back off and retry; do not retry more than 5 times.</p>""",
    """<h2>4. Error codes</h2>
<table><tr><th>HTTP</th><th>Code</th><th>Meaning and action</th></tr>
<tr><td>400</td><td>WMS-400-VALIDATION</td><td>Request body invalid. Fix the request; do not retry.</td></tr>
<tr><td>401</td><td>WMS-401-TOKEN</td><td>Token missing or expired. Get a new token.</td></tr>
<tr><td>404</td><td>WMS-404-ORDER</td><td>Order not found.</td></tr>
<tr><td>409</td><td>WMS-409-STATE</td><td>Order already dispatched or cancelled.</td></tr>
<tr><td>429</td><td>WMS-429-RATE</td><td>Rate limit exceeded. Wait for Retry-After.</td></tr>
<tr><td>503</td><td>WMS-503-MAINT</td><td>Maintenance window (Sundays 02:00-04:00 UK).</td></tr></table>
<h2>5. Change log</h2><p>v2.3 (15 November 2026): added /stock/{sku}. v2.2: idempotency keys required on dispatch.
v1 endpoints are retired on 31 March 2027.</p>
<p class="small">Fictional document generated for Claude developer training.</p>""",
]


# ----------------------------------------------------------------- images (Pillow)
def font(size: int):
    return ImageFont.load_default(size=size)  # Pillow 10.1+: scalable built-in font, no system fonts needed


def receipt_png() -> Path:
    img = Image.new("RGB", (900, 1100), "#ffffff")
    d = ImageDraw.Draw(img)
    y = 40
    for text, size in [("THE MILL HOTEL MANCHESTER", 40), ("22 Whitworth St, Manchester M1 6EU", 24),
                       ("VAT no. GB 000 2222 33", 22)]:
        d.text((60, y), text, fill="#111", font=font(size)); y += size + 16
    y += 20
    d.text((60, y), "GUEST FOLIO / RECEIPT   No. 55120", fill="#111", font=font(28)); y += 56
    for k, v in [("Guest", "Mr D. Okafor"), ("Company", "Aster Freight Ltd"), ("Arrival", "17/11/2026"),
                 ("Departure", "19/11/2026"), ("Room", "Superior double, 2 nights")]:
        d.text((60, y), f"{k}:", fill="#333", font=font(24)); d.text((300, y), v, fill="#111", font=font(24)); y += 40
    y += 20
    d.line((60, y, 840, y), fill="#999", width=2); y += 20
    rows = [("17/11 Room", "118.00"), ("18/11 Room", "118.00"), ("17/11 Dinner", "42.50"),
            ("17/11 Bar (2x wine)", "19.00"), ("18/11 Breakfast", "14.00")]
    for k, v in rows:
        d.text((60, y), k, fill="#111", font=font(26)); d.text((700, y), v, fill="#111", font=font(26)); y += 46
    d.line((60, y, 840, y), fill="#999", width=2); y += 20
    for k, v in [("Total (GBP)", "311.50"), ("incl. VAT 20%", "51.92"), ("Paid: Visa ****4421", "311.50")]:
        d.text((60, y), k, fill="#111", font=font(28)); d.text((700, y), v, fill="#111", font=font(28)); y += 50
    d.text((60, 1040), "Fictional receipt for Claude training", fill="#888", font=font(20))
    path = OUT / "receipt_hotel.png"; img.save(path); return path


def screenshot_png() -> Path:
    img = Image.new("RGB", (1280, 760), "#f4f6f9")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1280, 56), fill="#1f3b57")
    d.text((24, 14), "StackRoute WMS  |  Outbound orders  |  Manchester DC", fill="#fff", font=font(26))
    d.rectangle((24, 80, 1256, 150), fill="#fde2e1", outline="#d93025", width=2)
    d.text((44, 92), "Error WMS-429-RATE: Rate limit exceeded. Retry after 30 seconds.", fill="#a50e0e", font=font(26))
    d.text((44, 122), "Request: POST /v2/orders/ORD-77120/dispatch   14:32:07", fill="#a50e0e", font=font(20))
    headers = ["Order", "Customer", "Items", "Status", "Promised"]
    xs = [44, 240, 600, 720, 960]
    y = 180
    d.rectangle((24, y - 8, 1256, y + 38), fill="#e3e8ef")
    for x, h in zip(xs, headers):
        d.text((x, y), h, fill="#111", font=font(24))
    data = [("ORD-77118", "Halden Retail", "14", "Dispatched", "17 Dec 16:00"),
            ("ORD-77119", "Corvo Foods", "6", "Picking", "17 Dec 17:00"),
            ("ORD-77120", "Linden Pharma", "22", "Dispatch failed", "17 Dec 15:00"),
            ("ORD-77121", "Halden Retail", "3", "Awaiting stock", "18 Dec 10:00"),
            ("ORD-77122", "Mere Hardware", "9", "Packed", "17 Dec 18:00")]
    for row in data:
        y += 56
        for x, v in zip(xs, row):
            colour = "#a50e0e" if v == "Dispatch failed" else "#111"
            d.text((x, y), v, fill=colour, font=font(24))
    d.rectangle((1040, 680, 1256, 730), fill="#1f6f78")
    d.text((1070, 692), "Retry dispatch", fill="#fff", font=font(24))
    d.text((24, 700), "Fictional screenshot for Claude training", fill="#888", font=font(18))
    path = OUT / "wms_error_screenshot.png"; img.save(path); return path


def chart_png(name: str, title: str, values: dict[str, int]) -> Path:
    img = Image.new("RGB", (1000, 640), "#ffffff")
    d = ImageDraw.Draw(img)
    d.text((40, 24), title, fill="#111", font=font(32))
    d.text((40, 70), "Revenue by region, GBP thousands", fill="#555", font=font(22))
    base, top, left = 560, 130, 120
    d.line((left, top, left, base), fill="#333", width=2); d.line((left, base, 960, base), fill="#333", width=2)
    vmax = 600
    for tick in range(0, vmax + 1, 100):
        ty = base - (base - top) * tick / vmax
        d.text((50, ty - 12), str(tick), fill="#555", font=font(18))
        d.line((left, ty, 960, ty), fill="#eee", width=1)
    width = 120
    for i, (region, v) in enumerate(values.items()):
        x = left + 50 + i * 200
        h = (base - top) * v / vmax
        d.rectangle((x, base - h, x + width, base), fill="#1f6f78")
        d.text((x + 25, base - h - 30), str(v), fill="#111", font=font(22))
        d.text((x, base + 14), region, fill="#111", font=font(22))
    d.text((40, 610), "Fictional data for Claude training", fill="#888", font=font(16))
    path = OUT / name; img.save(path); return path


def rate_table_png() -> Path:
    img = Image.new("RGB", (1100, 520), "#ffffff")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Aster Freight - Pallet rate card 2027 (GBP per pallet, excl. VAT)", fill="#111", font=font(28))
    cols = ["Zone", "Up to 250 kg", "251-500 kg", "501-1000 kg", "Next-day surcharge"]
    rows = [["Zone A - Greater Manchester", "38.00", "46.00", "61.00", "12.00"],
            ["Zone B - North of England", "44.00", "53.00", "70.00", "14.00"],
            ["Zone C - Midlands and Wales", "49.00", "59.00", "78.00", "15.00"],
            ["Zone D - South and London", "56.00", "67.00", "89.00", "18.00"],
            ["Zone E - Scotland", "62.00", "74.00", "98.00", "22.00"]]
    xs = [40, 430, 600, 760, 920]
    y = 90
    d.rectangle((30, y - 6, 1070, y + 40), fill="#e3e8ef")
    for x, c in zip(xs, cols):
        d.text((x, y), c, fill="#111", font=font(20))
    for r in rows:
        y += 60
        d.line((30, y - 12, 1070, y - 12), fill="#ccc", width=1)
        for x, c in zip(xs, r):
            d.text((x, y), c, fill="#111", font=font(22))
    d.text((40, 480), "Valid 1 Jan - 31 Dec 2027. Fictional data for Claude training.", fill="#888", font=font(18))
    path = OUT / "rate_card_table.png"; img.save(path); return path


def scanned_pdf() -> Path:
    """An image-only PDF: no text layer, like a phone scan. Text extraction returns nothing."""
    img = Image.new("RGB", (1240, 1754), "#fbfaf6")  # A4 at 150 dpi
    d = ImageDraw.Draw(img)
    lines = [("DELIVERY NOTE  DN-30917", 48), ("", 20), ("From: Aster Freight Ltd, Manchester DC", 30),
             ("To: Linden Pharma, Unit 3, Speke Business Park, Liverpool L24 9GQ", 30),
             ("Date: 16 December 2026     Vehicle: MX24 KTV", 30), ("", 20),
             ("Pallets: 4   Gross weight: 1,860 kg   Temperature: 2-8 C", 30), ("", 20),
             ("Received in good condition: ______________", 30), ("Signed: J. Byrne   Time: 11:42", 30)]
    y = 120
    for text, size in lines:
        d.text((110, y), text, fill="#222", font=font(size)); y += size + 26
    img = img.rotate(0.8, fillcolor="#fbfaf6")  # slightly skewed, like a real scan
    buf = io.BytesIO(); img.save(buf, format="JPEG", quality=70)
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=buf.getvalue())
    path = OUT / "scanned_delivery_note.pdf"; doc.save(path); doc.close(); return path


def handbook_pdf() -> Path:
    """The Day 2 policy handbook as a long, multi-page PDF (large-document demo)."""
    import textwrap
    text = (ROOT / "data" / "policy_handbook.txt").read_text(encoding="utf-8")
    lines: list[str] = []
    for para in text.split("\n"):
        lines.extend(textwrap.wrap(para, 100) or [""])
    doc = pymupdf.open()
    per_page = 60
    for start in range(0, len(lines), per_page):
        page = doc.new_page(width=595, height=842)
        y = 50
        for line in lines[start:start + per_page]:
            page.insert_text((50, y), line, fontsize=9); y += 12.4
    for i, pg in enumerate(doc, 1):
        pg.insert_text((50, 822), f"Aster Freight policy handbook - page {i} of {len(doc)}", fontsize=8)
    path = OUT / "policy_handbook.pdf"; doc.save(path); doc.close(); return path


def invoice_png(invoice_pdf: Path) -> Path:
    """A photo-like image of the invoice: the 'business document image' demo."""
    doc = pymupdf.open(invoice_pdf)
    pix = doc[0].get_pixmap(dpi=110)
    path = OUT / "invoice_scan.png"; pix.save(path); doc.close(); return path


def main():
    made = [
        pdf("invoice_INV-2026-0412.pdf", [INVOICE_HTML], "Invoice INV-2026-0412"),
        pdf("contract_msa_brightwave.pdf", CONTRACT_PAGES, "MSA-2026-031"),
        pdf("proposal_training_bluepeak.pdf", PROPOSAL_PAGES, "BluePeak proposal BPL-PR-2611"),
        pdf("new_starter_form.pdf", [EMPLOYEE_HTML], "New starter form HR-NS-04"),
        pdf("wms_api_guide.pdf", TECH_PAGES, "StackRoute WMS API guide v2"),
        scanned_pdf(), handbook_pdf(), receipt_png(), screenshot_png(), rate_table_png(),
        chart_png("sales_q3.png", "Q3 2026 revenue", {"North": 420, "Midlands": 310, "South": 505, "Scotland": 180}),
        chart_png("sales_q4.png", "Q4 2026 revenue", {"North": 465, "Midlands": 290, "South": 540, "Scotland": 230}),
    ]
    made.append(invoice_png(made[0]))
    for p in made:
        print(f"wrote {p.relative_to(ROOT)}  ({p.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
