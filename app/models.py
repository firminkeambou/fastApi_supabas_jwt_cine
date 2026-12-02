from sqlmodel import SQLModel,Relationship,Field # SQLModel specifically build for python
from typing import Optional
from pydantic import field_validator
from datetime import datetime, timezone
from uuid import UUID, uuid4
from enum import Enum
import sqlalchemy as sa
"""
Only classes with table=True are database tables managed by Alembic. 
All other classes act purely as Pydantic validation schemas.
Relationship(back_populates="heroes"); it creates symbolic link that is not needed to be part of a payload in post requests

By default, SQLModel automatically converts your PascalCase class name (Team) into a lowercase table name (team) in the database
"""
# 1.Shared properties (used by all models whent it comes to reviews)
class ReviewBase(SQLModel):
    #product_id: int = Field(gt=0, description="ID of the item being reviewed")
    play_name:str = Field(index=True, description="play name of the product being reviewed")
    reviewer_name:str = Field( description="reviewer name of the product being reviewed")
    #user_id: UUID = Field(index=True,description="Supabase Auth User UUID")
    rating: int = Field(ge=1, le=5, description="Rating between 1 and 5")
    comment:Optional[str] = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def strip_whitespace(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if len(v) == 0:
                return None
        return v
# 2. Database table model:Review (includes primary key)
class Review(ReviewBase, table=True):
    __tablename__ = "reviews"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    

# 3. Input schema Review Create (what the client sends in POST)
class ReviewCreate(ReviewBase):
    pass
#the below class acts upon class Review permission read , fields or what should be read
# this could be called ReviewPublic as well

class ReviewPublic(ReviewBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

# fields that can be updated
class ReviewUpdate(SQLModel):
    rating:  Optional[int] =Field(default=None,ge=1,le=5) 
    comment: Optional[str] = Field(default=None, max_length=1000)

#### part 2 Models for handling orders and stats related======================================
#####################
# OrderStatus (Enum) -> preparing, picked_up, in_transit, delivered
# this like creating constants
class OrderStatus(str, Enum):
    PREPARING = "preparing"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"

# Database table for Orders
class OrderBase(SQLModel):
    customer_name: str
    delivery_address: str
    items: str
class Order(OrderBase, table=True):
    __tablename__ = "orders"
    id: Optional[int] = Field(default=None, primary_key=True)
    status: OrderStatus = Field(default=OrderStatus.PREPARING)
    created_at: datetime =  Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime =  Field(default_factory=lambda: datetime.now(timezone.utc))

# Schema for creating a new order
class OrderCreate(OrderBase):
    pass

# Schema for updating an order's status
class OrderUpdate(SQLModel):
    status: Optional[OrderStatus] = None
    delivery_address: Optional[str] = None

class OrderPublic(OrderBase):
    """Output schema for GET/POST responses."""
    id: int
    status: OrderStatus 
    created_at: datetime 
    updated_at: datetime
class StatusLog(SQLModel ):
    order_id: int
    old_status: str
    new_status: str
    changed_at: datetime

##extended tables that was  not part of the tutorial
###################################################
##################################################




# ==========================================
# TEAM SCHEMAS & TABLE
# ==========================================
class TeamBase(SQLModel):
    name: str = Field(index=True)
    headquarters: str

#relationship like Relationship(back_populates="team"), should appear only when creating the table Class
class Team(TeamBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    heroes: list["Hero"] = Relationship(back_populates="team")

class TeamCreate(TeamBase):
    """Input schema for POST /teams/ (no id allowed)."""
    pass


class TeamPublic(TeamBase):
    """Output schema for GET/POST responses (guarantees id is present)."""
    id: int
    heroes:list["Hero"]


class TeamUpdate(SQLModel):
    """Input schema for PATCH /teams/{id} (all fields optional)."""
    name: str | None = None
    headquarters: str | None = None


# ==========================================
# HERO SCHEMAS & TABLE
# ==========================================
class HeroBase(SQLModel):
    name: str = Field(index=True)
    secret_name: str
    age: int | None = Field(default=None, index=True)
    team_id: int | None = Field(default=None, foreign_key="team.id")


class Hero(HeroBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    team: Team | None = Relationship(back_populates="heroes") # actually, this line is only meant to add a relationship between hero table and team table


class HeroCreate(HeroBase):
    """Input schema for POST /heroes/."""
    pass


class HeroPublic(HeroBase):
    """Output schema for GET/POST responses."""
    id: int


class HeroUpdate(SQLModel):
    """Input schema for PATCH /heroes/{id}."""
    name: str | None = None
    secret_name: str | None = None
    age: int | None = None
    team_id: int | None = None


# ========================================================
# USER PROFILE SCHEMAS & TABLE; ESPECIALLY FOR POSTGRES
# ========================================================
# Supabase (Postgres): Register external 'auth.users' stub so SQLAlchemy resolves the FK.
    # Alembic's include_object filter ensures it is never created or dropped.
sa.Table(
    "users",
    SQLModel.metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    schema="auth",
    extend_existing=True,
    info={"skip_autogenerate": True},  # <-- Tells Alembic: reference only, never create/drop, in case it generates it, delete from the generated script before running "alembic upgrade head"
    )
AUTH_USERS_FK = "auth.users.id"
    
class UserProfileBase(SQLModel):
    username: str | None = Field(default=None, index=True)


class UserProfile(UserProfileBase, table=True):
    __tablename__ = "user_profiles" ## this instead of creating "userprofile" table, we will rathere create "user_profiles"

    id: UUID = Field(primary_key=True, foreign_key="auth.users.id")
    email: str = Field(index=True, unique=True)


class UserProfilePublic(UserProfileBase):
    """Output schema for GET/PATCH /profiles/me."""
    id: UUID
    email: str


class UserProfileUpdate(SQLModel):
    """Input schema for PATCH /profiles/me (prevents users from changing id or email)."""
    username: str | None = None 
