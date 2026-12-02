from fastapi import APIRouter,Query,HTTPException,Path,status
from sqlmodel import Session,select,func
from models import Order,OrderCreate,OrderStatus,OrderUpdate,OrderPublic, StatusLog
from database import SessionDep ## without this line, we can't do anything with the database, because, it yields a session whenever a new session is requested
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from datetime import datetime,date,timezone
from uuid import UUID, uuid4
router=APIRouter(prefix="/orders",tags=["orders"]) ## tags is gonna be used to group routes in docs (SWAGGER)

@router.post("/", response_model=OrderPublic, status_code=status.HTTP_201_CREATED)
def create_order(order_in:OrderCreate, session: SessionDep): # Session injection, session: SessionDep  is needed for database access Review.model_validate(review) at the runtime
    db_order = Order.model_validate(order_in) #this line prepare data for the database ;convert the validated input data into a table record; model_validate() skips the dictionary creation step entirely not like Review(**review.model_dump())
    #db_order.status = db_order.status.value
    print(f"${db_order}")
    try:
        session.add(db_order) #(Add to cart): places your db_review object into a "staging area" (the session) so SQLModel knows to save it to the database later.; # session.add_all(db_reviews) (adding many reiews at once)
        session.commit()    #(Checkout): This actually executes the SQL INSERT statement and permanently saves the data to your database.
        session.refresh(db_order) # Refresh each object if you need its generated ID/timestamps back
        return db_order #(Get the receipt): After committing, the database automatically generates values like the auto-incrementing id or created_at timestamp. refresh()
    except IntegrityError as e:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database constraint violated (e.g., invalid user_id or duplicate review)."
        )
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            
            detail="An unexpected database error occurred."
        )
########### getting orders
@router.get("/",response_model=list[OrderPublic])  ## because of router, this means "/review/"
def list_orders(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    status: OrderStatus | None = Query(default=None,description="Filter by order status"),
    created_date:str | None = Query(default=None, description="Filter by creation date(YYYY-MM-DD)"),
    skip:int = Query(0,ge=0,description="Number of orders to skip/offset"), # here , the default value is zero and should be greater or equal to 0
    limit:int = Query(10,ge=1,le=50,description="Max reviews to return at once"), # default 10, greater or equal to 1 and less or equal to 50
    ): 
   query = select(Order) # Order represents the Model Name
   
   if status:
       query =query.where(Order.status==status)

   if created_date:
           # Convert string to date if it isn't already a date object
        if isinstance(created_date, str):
            created_date = date.fromisoformat(created_date)

        start = datetime.combine(created_date,datetime.min.time(), tzinfo=timezone.utc)
        end = datetime.combine(created_date,datetime.max.time(), tzinfo=timezone.utc)
        query = query.where(Order.created_at >= start, Order.created_at <= end)

   query = query.offset(skip).limit(limit)
   return session.exec(query).all()
    

########### getting a single order
@router.get("/{order_id}",response_model=OrderPublic)  ## because of router, this means "/review/"
def get_order(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    order_id: int      # Because {review_id} is inside your route path (@router.get("/average/{play_name}")), FastAPI treats it as a required path parameter and rejects Query(None, ...)
    ): 
    order = session.get(Order, order_id)
    if not order:
            raise HTTPException (
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Review with ID {order_id} not found."
        ) 
    return order