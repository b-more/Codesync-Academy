from datetime import datetime
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
import os

from ..models import Payment, User, Course
from ..utils.security import generate_invoice_number, generate_receipt_number
from ..config import settings


class PDFService:
    def __init__(self):
        self.invoices_dir = os.path.join(settings.UPLOAD_DIR, "invoices")
        self.receipts_dir = os.path.join(settings.UPLOAD_DIR, "receipts")
        os.makedirs(self.invoices_dir, exist_ok=True)
        os.makedirs(self.receipts_dir, exist_ok=True)

    def generate_invoice(
        self,
        db: Session,
        payment: Payment,
        user: User,
        course: Course
    ) -> str:
        if not payment.invoice_number:
            payment.invoice_number = generate_invoice_number()
            db.commit()

        filename = f"{payment.invoice_number}.pdf"
        filepath = os.path.join(self.invoices_dir, filename)

        c = canvas.Canvas(filepath, pagesize=A4)
        width, height = A4

        # Header
        c.setFillColor(colors.HexColor("#1a2744"))
        c.rect(0, height - 3*cm, width, 3*cm, fill=1)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 24)
        c.drawString(2*cm, height - 2*cm, "CodeSync Academy")

        c.setFont("Helvetica", 10)
        c.drawString(2*cm, height - 2.5*cm, '"Transforming Zambia\'s Digital Future"')

        # Invoice title
        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 28)
        c.drawRightString(width - 2*cm, height - 5*cm, "INVOICE")

        # Invoice details
        c.setFont("Helvetica", 11)
        c.setFillColor(colors.HexColor("#6b7280"))
        c.drawRightString(width - 2*cm, height - 5.8*cm, f"Invoice #: {payment.invoice_number}")
        c.drawRightString(width - 2*cm, height - 6.4*cm, f"Date: {datetime.now().strftime('%B %d, %Y')}")

        # Bill To
        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 12)
        c.drawString(2*cm, height - 8*cm, "Bill To:")

        c.setFont("Helvetica", 11)
        c.setFillColor(colors.HexColor("#1f2937"))
        c.drawString(2*cm, height - 8.8*cm, user.full_name)
        c.drawString(2*cm, height - 9.4*cm, user.email)
        if user.phone:
            c.drawString(2*cm, height - 10*cm, user.phone)
        if user.address:
            c.drawString(2*cm, height - 10.6*cm, user.address)

        # Items table
        table_top = height - 13*cm

        # Table header
        c.setFillColor(colors.HexColor("#f8fafc"))
        c.rect(2*cm, table_top - 0.8*cm, width - 4*cm, 0.8*cm, fill=1)

        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(2.2*cm, table_top - 0.5*cm, "Description")
        c.drawRightString(width - 2.2*cm, table_top - 0.5*cm, "Amount")

        # Table row
        c.setFillColor(colors.HexColor("#1f2937"))
        c.setFont("Helvetica", 10)
        c.drawString(2.2*cm, table_top - 1.5*cm, f"Course: {course.title}")
        c.drawRightString(width - 2.2*cm, table_top - 1.5*cm, f"{payment.currency} {payment.amount:,.2f}")

        # Line
        c.setStrokeColor(colors.HexColor("#e5e7eb"))
        c.line(2*cm, table_top - 2*cm, width - 2*cm, table_top - 2*cm)

        # Total
        c.setFont("Helvetica-Bold", 12)
        c.setFillColor(colors.HexColor("#1a2744"))
        c.drawString(width - 8*cm, table_top - 3*cm, "Total:")
        c.drawRightString(width - 2.2*cm, table_top - 3*cm, f"{payment.currency} {payment.amount:,.2f}")

        # Payment info
        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 11)
        c.drawString(2*cm, table_top - 5*cm, "Payment Information:")

        c.setFont("Helvetica", 10)
        c.setFillColor(colors.HexColor("#1f2937"))
        c.drawString(2*cm, table_top - 5.8*cm, "Bank: First National Bank Zambia")
        c.drawString(2*cm, table_top - 6.4*cm, "Account Name: CodeSync Technologies")
        c.drawString(2*cm, table_top - 7*cm, "Account Number: 1234567890")
        c.drawString(2*cm, table_top - 7.6*cm, "Mobile Money: 0977123456")

        # Footer
        c.setFillColor(colors.HexColor("#6b7280"))
        c.setFont("Helvetica", 9)
        c.drawCentredString(width/2, 2*cm, "Thank you for choosing CodeSync Academy!")
        c.drawCentredString(width/2, 1.5*cm, "Contact: support@codesync.co.zm | +260 97 123 4567")

        c.save()

        return f"/uploads/invoices/{filename}"

    def generate_receipt(
        self,
        db: Session,
        payment: Payment,
        user: User,
        course: Course
    ) -> str:
        if not payment.receipt_number:
            payment.receipt_number = generate_receipt_number()
            db.commit()

        filename = f"{payment.receipt_number}.pdf"
        filepath = os.path.join(self.receipts_dir, filename)

        c = canvas.Canvas(filepath, pagesize=A4)
        width, height = A4

        # Header
        c.setFillColor(colors.HexColor("#1a2744"))
        c.rect(0, height - 3*cm, width, 3*cm, fill=1)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 24)
        c.drawString(2*cm, height - 2*cm, "CodeSync Academy")

        c.setFont("Helvetica", 10)
        c.drawString(2*cm, height - 2.5*cm, '"Transforming Zambia\'s Digital Future"')

        # Receipt title
        c.setFillColor(colors.HexColor("#10b981"))
        c.setFont("Helvetica-Bold", 28)
        c.drawRightString(width - 2*cm, height - 5*cm, "RECEIPT")

        # PAID watermark
        c.saveState()
        c.setFillColor(colors.HexColor("#10b981"))
        c.setFillAlpha(0.1)
        c.setFont("Helvetica-Bold", 80)
        c.translate(width/2, height/2)
        c.rotate(45)
        c.drawCentredString(0, 0, "PAID")
        c.restoreState()

        # Receipt details
        c.setFont("Helvetica", 11)
        c.setFillColor(colors.HexColor("#6b7280"))
        c.drawRightString(width - 2*cm, height - 5.8*cm, f"Receipt #: {payment.receipt_number}")
        c.drawRightString(width - 2*cm, height - 6.4*cm, f"Date: {payment.payment_date.strftime('%B %d, %Y') if payment.payment_date else datetime.now().strftime('%B %d, %Y')}")

        # Received From
        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 12)
        c.drawString(2*cm, height - 8*cm, "Received From:")

        c.setFont("Helvetica", 11)
        c.setFillColor(colors.HexColor("#1f2937"))
        c.drawString(2*cm, height - 8.8*cm, user.full_name)
        c.drawString(2*cm, height - 9.4*cm, user.email)

        # Payment details
        table_top = height - 12*cm

        c.setFillColor(colors.HexColor("#f8fafc"))
        c.rect(2*cm, table_top - 0.8*cm, width - 4*cm, 0.8*cm, fill=1)

        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(2.2*cm, table_top - 0.5*cm, "Description")
        c.drawRightString(width - 2.2*cm, table_top - 0.5*cm, "Amount")

        c.setFillColor(colors.HexColor("#1f2937"))
        c.setFont("Helvetica", 10)
        c.drawString(2.2*cm, table_top - 1.5*cm, f"Payment for: {course.title}")
        c.drawRightString(width - 2.2*cm, table_top - 1.5*cm, f"{payment.currency} {payment.amount:,.2f}")

        c.setStrokeColor(colors.HexColor("#e5e7eb"))
        c.line(2*cm, table_top - 2*cm, width - 2*cm, table_top - 2*cm)

        # Total
        c.setFont("Helvetica-Bold", 12)
        c.setFillColor(colors.HexColor("#10b981"))
        c.drawString(width - 8*cm, table_top - 3*cm, "Amount Paid:")
        c.drawRightString(width - 2.2*cm, table_top - 3*cm, f"{payment.currency} {payment.amount:,.2f}")

        # Payment method
        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 11)
        c.drawString(2*cm, table_top - 5*cm, "Payment Method:")
        c.setFont("Helvetica", 11)
        c.setFillColor(colors.HexColor("#1f2937"))
        c.drawString(6*cm, table_top - 5*cm, payment.payment_method or "N/A")

        if payment.transaction_id:
            c.setFont("Helvetica-Bold", 11)
            c.setFillColor(colors.HexColor("#1a2744"))
            c.drawString(2*cm, table_top - 5.8*cm, "Transaction ID:")
            c.setFont("Helvetica", 11)
            c.setFillColor(colors.HexColor("#1f2937"))
            c.drawString(6*cm, table_top - 5.8*cm, payment.transaction_id)

        # Footer
        c.setFillColor(colors.HexColor("#6b7280"))
        c.setFont("Helvetica", 9)
        c.drawCentredString(width/2, 2*cm, "Thank you for your payment!")
        c.drawCentredString(width/2, 1.5*cm, "Contact: support@codesync.co.zm | +260 97 123 4567")

        c.save()

        return f"/uploads/receipts/{filename}"


pdf_service = PDFService()
