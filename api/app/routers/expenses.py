from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from typing import List, Optional
from uuid import UUID
from datetime import datetime, date, timedelta
from decimal import Decimal
import uuid as uuid_lib

from ..database import get_db
from ..models import User
from ..models.system import ExpenseCategory, Expense, IncomeRecord
from ..middleware.auth import get_current_active_user, require_roles
from pydantic import BaseModel


router = APIRouter(prefix="/api/v1/expenses", tags=["Expenses"])


# ============================================
# SCHEMAS
# ============================================

class ExpenseCategoryCreate(BaseModel):
    name: str
    code: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = "bi-tag"
    color: Optional[str] = "#6c757d"
    budget_limit: Optional[float] = None


class ExpenseCategoryResponse(BaseModel):
    id: UUID
    name: str
    code: Optional[str]
    description: Optional[str]
    icon: Optional[str]
    color: Optional[str]
    budget_limit: Optional[float]
    is_active: bool
    total_expenses: float = 0
    month_expenses: float = 0

    class Config:
        from_attributes = True


class ExpenseCreate(BaseModel):
    category_id: UUID
    amount: float
    description: str
    vendor: Optional[str] = None
    reference_number: Optional[str] = None
    expense_date: date
    payment_method: str = "cash"
    payment_status: str = "paid"
    notes: Optional[str] = None


class ExpenseResponse(BaseModel):
    id: UUID
    category_id: UUID
    category_name: Optional[str] = None
    amount: float
    currency: str
    description: str
    vendor: Optional[str]
    reference_number: Optional[str]
    expense_date: date
    payment_method: str
    payment_status: str
    receipt_url: Optional[str]
    notes: Optional[str]
    created_by: UUID
    created_by_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class FinancialSummary(BaseModel):
    period: str
    total_income: float
    total_expenses: float
    net_balance: float
    income_breakdown: dict
    expense_breakdown: dict


# ============================================
# EXPENSE CATEGORY ENDPOINTS
# ============================================

@router.get("/categories", response_model=List[ExpenseCategoryResponse])
async def get_expense_categories(
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all expense categories with totals."""
    categories = db.query(ExpenseCategory).filter(ExpenseCategory.is_active == True).all()

    result = []
    today = date.today()
    month_start = date(today.year, today.month, 1)

    for cat in categories:
        response = ExpenseCategoryResponse.model_validate(cat)

        # Calculate total expenses
        total = db.query(func.sum(Expense.amount)).filter(
            Expense.category_id == cat.id
        ).scalar() or 0
        response.total_expenses = float(total)

        # Calculate this month's expenses
        month_total = db.query(func.sum(Expense.amount)).filter(
            Expense.category_id == cat.id,
            Expense.expense_date >= month_start
        ).scalar() or 0
        response.month_expenses = float(month_total)

        result.append(response)

    return result


@router.post("/categories", response_model=ExpenseCategoryResponse)
async def create_expense_category(
    data: ExpenseCategoryCreate,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Create a new expense category."""
    # Generate code if not provided
    if not data.code:
        count = db.query(ExpenseCategory).count()
        data.code = f"EXP{count + 1:03d}"

    category = ExpenseCategory(
        name=data.name,
        code=data.code,
        description=data.description,
        icon=data.icon,
        color=data.color,
        budget_limit=Decimal(str(data.budget_limit)) if data.budget_limit else None
    )

    db.add(category)
    db.commit()
    db.refresh(category)

    return ExpenseCategoryResponse.model_validate(category)


@router.put("/categories/{category_id}", response_model=ExpenseCategoryResponse)
async def update_expense_category(
    category_id: UUID,
    data: ExpenseCategoryCreate,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Update an expense category."""
    category = db.query(ExpenseCategory).filter(ExpenseCategory.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    category.name = data.name
    category.description = data.description
    category.icon = data.icon
    category.color = data.color
    category.budget_limit = Decimal(str(data.budget_limit)) if data.budget_limit else None

    db.commit()
    db.refresh(category)

    return ExpenseCategoryResponse.model_validate(category)


@router.delete("/categories/{category_id}")
async def delete_expense_category(
    category_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Soft delete an expense category."""
    category = db.query(ExpenseCategory).filter(ExpenseCategory.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    # Check if category has expenses
    expense_count = db.query(Expense).filter(Expense.category_id == category_id).count()
    if expense_count > 0:
        # Soft delete
        category.is_active = False
        db.commit()
        return {"message": "Category deactivated (has associated expenses)"}
    else:
        # Hard delete
        db.delete(category)
        db.commit()
        return {"message": "Category deleted"}


# ============================================
# EXPENSE ENDPOINTS
# ============================================

@router.get("/", response_model=List[ExpenseResponse])
async def get_expenses(
    category_id: Optional[UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    payment_status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get expenses with filtering."""
    query = db.query(Expense)

    if category_id:
        query = query.filter(Expense.category_id == category_id)
    if date_from:
        query = query.filter(Expense.expense_date >= date_from)
    if date_to:
        query = query.filter(Expense.expense_date <= date_to)
    if payment_status:
        query = query.filter(Expense.payment_status == payment_status)
    if search:
        query = query.filter(
            (Expense.description.ilike(f"%{search}%")) |
            (Expense.vendor.ilike(f"%{search}%"))
        )

    expenses = query.order_by(Expense.expense_date.desc()).limit(limit).all()

    result = []
    for exp in expenses:
        response = ExpenseResponse.model_validate(exp)

        # Get category name
        if exp.category:
            response.category_name = exp.category.name

        # Get creator name
        creator = db.query(User).filter(User.id == exp.created_by).first()
        if creator:
            response.created_by_name = f"{creator.first_name} {creator.last_name}"

        result.append(response)

    return result


@router.post("/", response_model=ExpenseResponse)
async def create_expense(
    data: ExpenseCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Create a new expense."""
    # Verify category exists
    category = db.query(ExpenseCategory).filter(ExpenseCategory.id == data.category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    expense = Expense(
        category_id=data.category_id,
        amount=Decimal(str(data.amount)),
        description=data.description,
        vendor=data.vendor,
        reference_number=data.reference_number,
        expense_date=data.expense_date,
        payment_method=data.payment_method,
        payment_status=data.payment_status,
        notes=data.notes,
        created_by=current_user.id
    )

    db.add(expense)
    db.commit()
    db.refresh(expense)

    response = ExpenseResponse.model_validate(expense)
    response.category_name = category.name
    response.created_by_name = f"{current_user.first_name} {current_user.last_name}"

    return response


@router.get("/{expense_id}", response_model=ExpenseResponse)
async def get_expense(
    expense_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get a specific expense."""
    expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    response = ExpenseResponse.model_validate(expense)
    if expense.category:
        response.category_name = expense.category.name

    creator = db.query(User).filter(User.id == expense.created_by).first()
    if creator:
        response.created_by_name = f"{creator.first_name} {creator.last_name}"

    return response


@router.put("/{expense_id}", response_model=ExpenseResponse)
async def update_expense(
    expense_id: UUID,
    data: ExpenseCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Update an expense."""
    expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    expense.category_id = data.category_id
    expense.amount = Decimal(str(data.amount))
    expense.description = data.description
    expense.vendor = data.vendor
    expense.reference_number = data.reference_number
    expense.expense_date = data.expense_date
    expense.payment_method = data.payment_method
    expense.payment_status = data.payment_status
    expense.notes = data.notes

    db.commit()
    db.refresh(expense)

    return ExpenseResponse.model_validate(expense)


@router.delete("/{expense_id}")
async def delete_expense(
    expense_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Delete an expense."""
    expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    db.delete(expense)
    db.commit()

    return {"message": "Expense deleted"}


# ============================================
# FINANCIAL SUMMARY ENDPOINTS
# ============================================

@router.get("/summary/dashboard")
async def get_dashboard_summary(
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get comprehensive financial dashboard summary."""
    from ..models.system import Payment, StudentFeeAccount

    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = date(today.year, today.month, 1)
    year_start = date(today.year, 1, 1)

    def get_income_for_period(start_date, end_date=None):
        query = db.query(func.sum(Payment.amount)).filter(
            Payment.status == 'completed',
            Payment.payment_date >= start_date
        )
        if end_date:
            query = query.filter(Payment.payment_date <= end_date)
        return float(query.scalar() or 0)

    def get_expenses_for_period(start_date, end_date=None):
        query = db.query(func.sum(Expense.amount)).filter(
            Expense.expense_date >= start_date
        )
        if end_date:
            query = query.filter(Expense.expense_date <= end_date)
        return float(query.scalar() or 0)

    # Calculate for different periods
    today_income = get_income_for_period(today, today)
    today_expenses = get_expenses_for_period(today, today)

    week_income = get_income_for_period(week_start)
    week_expenses = get_expenses_for_period(week_start)

    month_income = get_income_for_period(month_start)
    month_expenses = get_expenses_for_period(month_start)

    year_income = get_income_for_period(year_start)
    year_expenses = get_expenses_for_period(year_start)

    # Get expense breakdown by category (this month)
    expense_by_category = db.query(
        ExpenseCategory.name,
        ExpenseCategory.color,
        func.sum(Expense.amount).label('total')
    ).join(Expense).filter(
        Expense.expense_date >= month_start
    ).group_by(ExpenseCategory.id, ExpenseCategory.name, ExpenseCategory.color).all()

    # Get fee collection stats
    total_expected = float(db.query(func.sum(StudentFeeAccount.total_fee)).scalar() or 0)
    total_collected = float(db.query(func.sum(StudentFeeAccount.amount_paid)).scalar() or 0)
    total_outstanding = float(db.query(func.sum(StudentFeeAccount.balance)).filter(
        StudentFeeAccount.balance > 0
    ).scalar() or 0)

    return {
        "today": {
            "income": today_income,
            "expenses": today_expenses,
            "net": today_income - today_expenses
        },
        "this_week": {
            "income": week_income,
            "expenses": week_expenses,
            "net": week_income - week_expenses
        },
        "this_month": {
            "income": month_income,
            "expenses": month_expenses,
            "net": month_income - month_expenses
        },
        "this_year": {
            "income": year_income,
            "expenses": year_expenses,
            "net": year_income - year_expenses
        },
        "expense_breakdown": [
            {"name": cat[0], "color": cat[1], "amount": float(cat[2])}
            for cat in expense_by_category
        ],
        "fee_collection": {
            "expected": total_expected,
            "collected": total_collected,
            "outstanding": total_outstanding,
            "collection_rate": round((total_collected / total_expected * 100), 1) if total_expected > 0 else 0
        }
    }


@router.get("/summary/monthly-trend")
async def get_monthly_trend(
    year: Optional[int] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get monthly income vs expenses trend."""
    from ..models.system import Payment

    if not year:
        year = date.today().year

    months = []
    for month in range(1, 13):
        # Income for the month
        income = db.query(func.sum(Payment.amount)).filter(
            Payment.status == 'completed',
            extract('year', Payment.payment_date) == year,
            extract('month', Payment.payment_date) == month
        ).scalar() or 0

        # Expenses for the month
        expenses = db.query(func.sum(Expense.amount)).filter(
            extract('year', Expense.expense_date) == year,
            extract('month', Expense.expense_date) == month
        ).scalar() or 0

        months.append({
            "month": month,
            "month_name": date(year, month, 1).strftime("%B"),
            "income": float(income),
            "expenses": float(expenses),
            "net": float(income) - float(expenses)
        })

    return {"year": year, "months": months}
