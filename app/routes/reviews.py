from fastapi import APIRouter,Query,HTTPException,Path,status
from sqlmodel import Session,select,func
from models import Review,ReviewCreate,ReviewPublic,ReviewUpdate
from database import SessionDep ## without this line, we can't do anything with the database
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from datetime import datetime,timezone
from uuid import UUID, uuid4
router=APIRouter(prefix="/review",tags=["reviews"]) ## tags is gonna be used to group routes in the doc (SWAGGER)

#session.add(db_review) is pretty important as it helps us to prepare a transaction; meaning  you can have many "session.add" before committing
@router.post("/", response_model=ReviewPublic, status_code=status.HTTP_201_CREATED)
def create_review(review_in:ReviewCreate, session: SessionDep): # Session injection, session: SessionDep  is needed for database access Review.model_validate(review) at the runtime
    db_review = Review.model_validate(review_in) #this line prepare data for the database ;convert the validated input data into a table record; model_validate() skips the dictionary creation step entirely not like Review(**review.model_dump())
    try:
        session.add(db_review) #(Add to cart): places your db_review object into a "staging area" (the session) so SQLModel knows to save it to the database later.; # session.add_all(db_reviews) (adding many reiews at once)
        session.commit()    #(Checkout): This actually executes the SQL INSERT statement and permanently saves the data to your database.
        session.refresh(db_review) # Refresh each object if you need its generated ID/timestamps back
        return db_review #(Get the receipt): After committing, the database automatically generates values like the auto-incrementing id or created_at timestamp. refresh()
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

#the below list_reviews handles pagination, that is why we have skip= offset

@router.get("/",response_model=list[ReviewPublic])  ## because of router, this means "/review/"
def list_reviews(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    play_name:str  = Query(None,description="Filter by play name"),   # None here no default value is accepted
    skip:int = Query(0,ge=0,description="Number of reviews to skip/offset"), # here , the default value is zero and should be greater or equal to 0
    limit:int = Query(10,ge=1,le=50,description="Max reviews to return"), # default 10, greater or equal to 1 and less or equal to 50
    ): 
    query = select(Review)
    if play_name:
        query = query.where(Review.play_name==play_name)
    query = query.offset(skip).limit(limit)

    return session.exec(query).all()

#### average rating based on play name
@router.get("/average/{play_name}")  ## because of router, this means "/review/"
def get_average_rating(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    play_name:str   = Path(..., description="The name of the play"),   # Because {play_name} is inside your route path (@router.get("/average/{play_name}")), FastAPI treats it as a required path parameter and rejects Query(None, ...)
    ): 
    result = session.exec(
        select(func.avg(Review.rating), func.count(Review.id)).where(
          Review.play_name==play_name  
        )
    ).first()
    avg_rating,total_reviews = result   #destructuring in python
    if total_reviews ==0:
        raise HTTPException (status_code=404, detail=f"no review found for {play_name}")      # feel free to write custom exception
    return {
        "play_name":play_name,
        "average_rating":round(avg_rating,2),
        "total_reviews":total_reviews
    }

#### review  based on id 
@router.get("/{review_id}",response_model=ReviewPublic)  ## because of router, this means "/review/"
def get_review(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    review_id: UUID      # Because {review_id} is inside your route path (@router.get("/average/{play_name}")), FastAPI treats it as a required path parameter and rejects Query(None, ...)
    ): 
    review = session.get(Review,review_id)
    if not review:
            raise HTTPException (
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Review with ID {review_id} not found."
        ) 
    return review

#### Patch a review  based on id 
@router.patch ("/{review_id}",response_model=ReviewPublic)  ## because of router, this means "/review/"
def update_review(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    update:ReviewUpdate,
    review_id:str   = Path(..., description="the review id"),   # Because {review_id} is inside your route path (@router.get("/average/{play_name}")), FastAPI treats it as a required path parameter and rejects Query(None, ...)
    
    ): 
    db_review = session.get(Review, review_id)
    if not db_review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cannot update: Review with ID {review_id} not found."
        )

    # Extract only the fields provided in the request payload
    update_data = update.model_dump(exclude_unset=True)  # Extract only the fields provided in the request payload
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid fields provided for update."
        )
        # Apply updates and refresh timestamp
    db_review.sqlmodel_update(update_data)
    db_review.updated_at = datetime.now(timezone.utc)
    # Apply updates and refresh timestamp
    """ for key,value in update_data.items():
         setattr(review,key,value)
    session.add(review)
    session.commit()
    session.refresh(review)
         
    return review """
    try:
        session.add(db_review)
        session.commit()
        session.refresh(db_review)
        return db_review
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Update failed due to database constraint violation."
        )
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update review due to a database error."
        )
#### Delete a review  based on id 
@router.delete("/{review_id}")  ## because of router, this means "/review/"
def update_review(
    session: SessionDep,    # No default value comes first; # SessionDep helps  access the  database
    review_id:str   = Path(..., description="the review id"),   # Because {review_id} is inside your route path (@router.get("/average/{play_name}")), FastAPI treats it as a required path parameter and rejects Query(None, ...)
    
    ): 
    db_review = session.get(Review,review_id)
    if not db_review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cannot delete: Review with ID {review_id} not found."
        )
    try:
        session.delete(db_review)
        session.commit()    
        return {"messages":"successfully deleted"}
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete review because other records depend on it."
        )
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete review due to a database error."
        )
