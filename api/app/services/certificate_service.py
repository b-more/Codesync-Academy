from datetime import date
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfgen import canvas
import qrcode
import io
import os

from ..models import Certificate, Enrollment, User, Course
from ..utils.security import generate_certificate_number
from ..config import settings


class CertificateService:
    def __init__(self):
        self.certificates_dir = os.path.join(settings.UPLOAD_DIR, "certificates")
        os.makedirs(self.certificates_dir, exist_ok=True)

    def create_certificate(
        self,
        db: Session,
        enrollment_id: UUID,
        final_grade: Optional[float] = None
    ) -> Certificate:
        enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
        if not enrollment:
            raise ValueError("Enrollment not found")

        # Check if certificate already exists
        existing = db.query(Certificate).filter(
            Certificate.enrollment_id == enrollment_id
        ).first()
        if existing:
            return existing

        certificate_number = generate_certificate_number()

        certificate = Certificate(
            enrollment_id=enrollment_id,
            user_id=enrollment.user_id,
            course_id=enrollment.course_id,
            certificate_number=certificate_number,
            final_grade=final_grade,
            issue_date=date.today()
        )

        db.add(certificate)
        db.commit()
        db.refresh(certificate)

        # Generate PDF
        pdf_path = self.generate_certificate_pdf(db, certificate)
        certificate.certificate_url = pdf_path
        db.commit()

        return certificate

    def generate_certificate_pdf(self, db: Session, certificate: Certificate) -> str:
        user = db.query(User).filter(User.id == certificate.user_id).first()
        course = db.query(Course).filter(Course.id == certificate.course_id).first()

        filename = f"{certificate.certificate_number}.pdf"
        filepath = os.path.join(self.certificates_dir, filename)

        # Create PDF
        c = canvas.Canvas(filepath, pagesize=landscape(A4))
        width, height = landscape(A4)

        # Background gradient effect (simplified as solid colors)
        c.setFillColor(colors.HexColor("#1a2744"))
        c.rect(0, height - 2*cm, width, 2*cm, fill=1)
        c.rect(0, 0, width, 2*cm, fill=1)

        # Border
        c.setStrokeColor(colors.HexColor("#2563eb"))
        c.setLineWidth(3)
        c.rect(1*cm, 1*cm, width - 2*cm, height - 2*cm)

        # Inner border
        c.setStrokeColor(colors.HexColor("#06b6d4"))
        c.setLineWidth(1)
        c.rect(1.5*cm, 1.5*cm, width - 3*cm, height - 3*cm)

        # Title
        c.setFillColor(colors.HexColor("#1a2744"))
        c.setFont("Helvetica-Bold", 36)
        c.drawCentredString(width/2, height - 4*cm, "CERTIFICATE OF COMPLETION")

        # Company name
        c.setFont("Helvetica", 14)
        c.setFillColor(colors.HexColor("#2563eb"))
        c.drawCentredString(width/2, height - 5*cm, "CodeSync Academy")

        # Main text
        c.setFillColor(colors.HexColor("#1f2937"))
        c.setFont("Helvetica", 14)
        c.drawCentredString(width/2, height - 7*cm, "This is to certify that")

        # Student name
        c.setFont("Helvetica-Bold", 28)
        c.setFillColor(colors.HexColor("#1a2744"))
        c.drawCentredString(width/2, height - 9*cm, user.full_name)

        # Completion text
        c.setFont("Helvetica", 14)
        c.setFillColor(colors.HexColor("#1f2937"))
        c.drawCentredString(width/2, height - 11*cm, "has successfully completed the course")

        # Course name
        c.setFont("Helvetica-Bold", 20)
        c.setFillColor(colors.HexColor("#2563eb"))
        c.drawCentredString(width/2, height - 13*cm, course.title)

        # Date and certificate number
        c.setFont("Helvetica", 11)
        c.setFillColor(colors.HexColor("#6b7280"))
        c.drawCentredString(width/2, height - 15*cm, f"Issue Date: {certificate.issue_date.strftime('%B %d, %Y')}")
        c.drawCentredString(width/2, height - 15.5*cm, f"Certificate No: {certificate.certificate_number}")

        # Grade if available
        if certificate.final_grade:
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(colors.HexColor("#10b981"))
            c.drawCentredString(width/2, height - 16.5*cm, f"Final Grade: {certificate.final_grade}%")

        # Generate QR code
        qr_data = f"{settings.API_URL}/api/v1/certificates/verify/{certificate.certificate_number}"
        qr = qrcode.QRCode(version=1, box_size=5, border=2)
        qr.add_data(qr_data)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white")

        # Save QR to buffer and add to PDF
        qr_buffer = io.BytesIO()
        qr_img.save(qr_buffer, format="PNG")
        qr_buffer.seek(0)

        # Add QR code to PDF
        from reportlab.lib.utils import ImageReader
        qr_reader = ImageReader(qr_buffer)
        c.drawImage(qr_reader, width - 4*cm, 2*cm, width=2.5*cm, height=2.5*cm)

        # Signature line
        c.setStrokeColor(colors.HexColor("#1a2744"))
        c.setLineWidth(1)
        c.line(3*cm, 3.5*cm, 8*cm, 3.5*cm)
        c.setFont("Helvetica", 10)
        c.setFillColor(colors.HexColor("#6b7280"))
        c.drawCentredString(5.5*cm, 3*cm, "Director, CodeSync Academy")

        # Tagline
        c.setFont("Helvetica-Oblique", 10)
        c.setFillColor(colors.HexColor("#06b6d4"))
        c.drawCentredString(width/2, 2.5*cm, '"Transforming Zambia\'s Digital Future"')

        c.save()

        return f"/uploads/certificates/{filename}"

    def verify_certificate(self, db: Session, certificate_number: str) -> Optional[dict]:
        certificate = db.query(Certificate).filter(
            Certificate.certificate_number == certificate_number
        ).first()

        if not certificate:
            return None

        user = db.query(User).filter(User.id == certificate.user_id).first()
        course = db.query(Course).filter(Course.id == certificate.course_id).first()

        return {
            "valid": True,
            "certificate_number": certificate.certificate_number,
            "student_name": user.full_name,
            "course_name": course.title,
            "issue_date": certificate.issue_date.isoformat(),
            "final_grade": float(certificate.final_grade) if certificate.final_grade else None
        }


certificate_service = CertificateService()
