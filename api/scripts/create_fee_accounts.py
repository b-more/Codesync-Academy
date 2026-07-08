"""
Script to create fee accounts for existing enrolled students who don't have one.
Run this once to backfill fee accounts for students enrolled before the fee system was added.

Usage: docker exec -it codesync-academy_api_1 python scripts/create_fee_accounts.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from decimal import Decimal
from datetime import datetime
from sqlalchemy import text
from app.database import SessionLocal
from app.models.course import Course, Enrollment
from app.models.system import StudentFeeAccount

def create_fee_accounts_for_existing_students():
    """Create fee accounts for all enrollments that don't have one."""
    db = SessionLocal()

    try:
        # Find enrollments without fee accounts
        enrollments_without_fee = db.execute(text("""
            SELECT e.id, e.user_id, e.course_id, e.status, c.price, c.title
            FROM enrollments e
            JOIN courses c ON e.course_id = c.id
            LEFT JOIN student_fee_accounts sfa ON e.id = sfa.enrollment_id
            WHERE sfa.id IS NULL
        """)).fetchall()

        print(f"Found {len(enrollments_without_fee)} enrollments without fee accounts")

        created_count = 0
        for enrollment in enrollments_without_fee:
            enrollment_id = enrollment[0]
            user_id = enrollment[1]
            course_id = enrollment[2]
            enrollment_status = enrollment[3]
            course_price = enrollment[4] or 0
            course_title = enrollment[5]

            total_fee = Decimal(str(course_price))

            # Determine fee status based on enrollment status
            # If enrollment is active, assume fees are paid (for legacy students)
            # If enrollment is pending, fees are pending
            if enrollment_status == 'active':
                # For active enrollments, mark as paid (legacy assumption)
                fee_status = 'paid'
                amount_paid = total_fee
                balance = Decimal('0')
            else:
                # For pending enrollments, fees are pending
                fee_status = 'pending' if total_fee > 0 else 'paid'
                amount_paid = Decimal('0')
                balance = total_fee

            fee_account = StudentFeeAccount(
                user_id=user_id,
                enrollment_id=enrollment_id,
                course_id=course_id,
                total_fee=total_fee,
                amount_paid=amount_paid,
                balance=balance,
                status=fee_status,
                payment_plan='full',
                currency='ZMW',
                notes=f'Auto-created for existing enrollment. Course: {course_title}'
            )

            db.add(fee_account)
            created_count += 1
            print(f"  Created fee account for enrollment {enrollment_id} - Course: {course_title}, Fee: K{total_fee}, Status: {fee_status}")

        db.commit()
        print(f"\nSuccessfully created {created_count} fee accounts")

    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    print("Creating fee accounts for existing students...")
    print("=" * 60)
    create_fee_accounts_for_existing_students()
    print("=" * 60)
    print("Done!")
