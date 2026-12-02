from fastapi import APIRouter,Query,HTTPException,Path,status
from sqlmodel import Session,select,func
from models import Order,OrderCreate,OrderStatus,OrderUpdate,OrderPublic, StatusLog
from database import SessionDep ## without this line, we can't do anything with the database, because, it yields a session whenever a new session is requested
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from datetime import datetime,date,timezone

router=APIRouter(prefix="/stats",tags=["stats"]) ## tags is gonna be used to group routes in docs (SWAGGER)
@router.get("/daily")
def daily_summary(
    session: SessionDep,
    summary_date: date | None = Query(default=None, description="Date for summary (YYYY-MM-DD)"),
    
): 
    if summary_date is None:
        summary_date = date.today()

    start = datetime.combine(summary_date, datetime.min.time(), tzinfo=timezone.utc)
    end = datetime.combine(summary_date, datetime.max.time(), tzinfo=timezone.utc)

    summary = {}
    total = 0

    for status in OrderStatus:
        count = session.exec(
            select(func.count(Order.id)).where(
                Order.created_at >= start,
                Order.created_at <= end,
                Order.status == status
            )
            ).one()
        summary[status.value] = count
        total += count

    return {
        "date": summary_date.isoformat(),
        "total_orders": total,
        "by_status": summary
    }