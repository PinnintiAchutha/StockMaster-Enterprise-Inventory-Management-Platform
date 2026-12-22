"""Professional PDF invoice generator using ReportLab."""

from __future__ import annotations

import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from stockmaster.models.invoice import Invoice


def render_invoice_pdf(invoice: Invoice, *, company_name: str = "StockMaster Enterprise") -> bytes:
    """Render an Invoice ORM instance into a formatted PDF document."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f"Invoice {invoice.invoice_number}")
    styles = getSampleStyleSheet()
    elements: list[Any] = [
        Paragraph(company_name, styles["Title"]),
        Paragraph(
            f"<b>{invoice.invoice_type.upper()} INVOICE</b> &nbsp;|&nbsp; "
            f"Number: {invoice.invoice_number} &nbsp;|&nbsp; Status: {invoice.status.upper()}",
            styles["Heading2"],
        ),
        Paragraph(
            f"Issue Date: {invoice.issue_date.isoformat()} &nbsp;&nbsp; "
            f"Due Date: {invoice.due_date.isoformat() if invoice.due_date else 'N/A'}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    table_data: list[list[str]] = [["Description", "Qty", "Unit Price", "Tax", "Discount", "Total"]]
    for line in invoice.lines:
        table_data.append(
            [
                line.description[:45],
                str(line.quantity),
                f"${float(line.unit_price):,.2f}",
                f"${float(line.tax_amount):,.2f}",
                f"${float(line.discount_amount):,.2f}",
                f"${float(line.line_total):,.2f}",
            ]
        )

    table = Table(table_data, colWidths=[220, 45, 75, 65, 65, 75], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F6F9")]),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 16))
    elements.append(
        Paragraph(
            f"<b>Subtotal:</b> ${float(invoice.subtotal):,.2f}<br/>"
            f"<b>Tax:</b> ${float(invoice.tax_amount):,.2f}<br/>"
            f"<b>Discount:</b> -${float(invoice.discount_amount):,.2f}<br/>"
            f"<b>Total Amount:</b> ${float(invoice.total_amount):,.2f}<br/>"
            f"<b>Amount Paid:</b> ${float(invoice.amount_paid):,.2f}<br/>"
            f"<b>Balance Due:</b> ${float(invoice.balance_due):,.2f}",
            styles["Normal"],
        )
    )
    doc.build(elements)
    return buf.getvalue()
