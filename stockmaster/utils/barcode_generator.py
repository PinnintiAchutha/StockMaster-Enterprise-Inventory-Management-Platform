"""Pure-Python local Code128-B SVG barcode and PDF label sheet generator.

Zero external APIs or network calls required.
"""

from __future__ import annotations

import io
from typing import Any

from reportlab.graphics.barcode import code128
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

# Code 128B encoding patterns (bar/space widths) for ASCII 32..126 + Start/Stop
CODE128_PATTERNS: list[str] = [
    "212222", "222122", "222221", "121223", "121322", "131222", "122213", "122312",
    "132212", "221213", "221312", "231212", "112232", "122132", "122231", "113222",
    "123122", "123221", "223211", "221132", "221231", "213212", "223112", "312131",
    "311222", "321122", "321221", "312212", "322112", "322211", "212123", "212321",
    "232121", "111323", "131123", "131321", "112313", "132113", "132311", "211313",
    "231113", "231311", "112133", "112331", "132131", "113123", "113321", "133121",
    "313121", "211331", "231131", "213113", "213311", "213131", "311123", "311321",
    "331121", "312113", "312311", "332111", "314111", "221411", "431111", "111224",
    "111422", "121124", "121421", "141122", "141221", "112214", "112412", "122114",
    "122411", "142112", "142211", "241211", "221114", "413111", "241112", "134111",
    "111242", "121142", "121241", "114212", "124112", "124211", "411212", "421112",
    "421211", "212141", "214121", "412121", "111143", "111341", "131141", "114113",
    "114311", "411113", "411311", "113141", "114131", "311141", "411131", "211412",
    "211214", "211232", "2331112",
]
START_B = 104
STOP_CODE = 106


def generate_code128_svg(text: str, *, bar_width: int = 2, height: int = 60) -> str:
    """Generate a self-contained SVG string encoding text in Code 128B."""
    clean = "".join(ch if 32 <= ord(ch) <= 126 else "-" for ch in text)
    if not clean:
        clean = "SKU-000"

    codes = [START_B]
    checksum = START_B
    for idx, ch in enumerate(clean, start=1):
        val = ord(ch) - 32
        codes.append(val)
        checksum += val * idx
    codes.append(checksum % 103)
    codes.append(STOP_CODE)

    bars_pattern = "".join(CODE128_PATTERNS[c] for c in codes)
    total_modules = sum(int(d) for d in bars_pattern)
    width = (total_modules + 20) * bar_width

    rects: list[str] = []
    x = 10 * bar_width
    for pos, ch_w in enumerate(bars_pattern):
        w = int(ch_w) * bar_width
        if pos % 2 == 0:
            rects.append(f'<rect x="{x}" y="8" width="{w}" height="{height}" fill="#0f172a"/>')
        x += w

    svg_height = height + 30
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{svg_height}" '
        f'viewBox="0 0 {width} {svg_height}">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'{"".join(rects)}'
        f'<text x="{width // 2}" y="{height + 24}" text-anchor="middle" '
        f'font-family="monospace" font-size="12" fill="#0f172a">{clean}</text>'
        f"</svg>"
    )


def generate_barcode_label_sheet_pdf(labels: list[dict[str, Any]]) -> bytes:
    """Generate a printable 3-column PDF sheet of product barcode labels."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    page_w, page_h = letter

    cols = 3
    rows_per_page = 8
    margin_x = 0.4 * inch
    margin_y = 0.5 * inch
    cell_w = (page_w - 2 * margin_x) / cols
    cell_h = (page_h - 2 * margin_y) / rows_per_page

    for idx, item in enumerate(labels):
        pos_in_page = idx % (cols * rows_per_page)
        if idx > 0 and pos_in_page == 0:
            c.showPage()

        col = pos_in_page % cols
        row = pos_in_page // cols
        x0 = margin_x + col * cell_w
        y0 = page_h - margin_y - (row + 1) * cell_h

        c.setStrokeColorRGB(0.85, 0.88, 0.92)
        c.rect(x0 + 4, y0 + 4, cell_w - 8, cell_h - 8)

        sku = str(item.get("sku", ""))[:24]
        name = str(item.get("name", ""))[:28]
        price = item.get("selling_price", "")

        c.setFont("Helvetica-Bold", 8)
        c.drawString(x0 + 10, y0 + cell_h - 18, name)

        barcode_obj = code128.Code128(sku, barHeight=26, barWidth=0.9)
        barcode_obj.drawOn(c, x0 + 8, y0 + 22)

        c.setFont("Helvetica", 7)
        c.drawString(x0 + 10, y0 + 10, f"SKU: {sku}")
        if price != "":
            c.drawRightString(x0 + cell_w - 12, y0 + 10, f"${float(price):,.2f}")

    c.save()
    return buf.getvalue()
