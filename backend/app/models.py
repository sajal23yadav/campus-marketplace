"""Tables. The rules that must never break live in the database as constraints."""
import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Category(enum.StrEnum):
    books = "books"
    electronics = "electronics"
    cycles = "cycles"
    room = "room"
    lab = "lab"
    sports = "sports"
    music = "music"
    other = "other"


class Condition(enum.StrEnum):
    new = "new"
    good = "good"
    worn = "worn"


class ListingStatus(enum.StrEnum):
    active = "active"        # open to offers
    reserved = "reserved"    # one offer accepted, waiting for the handover
    sold = "sold"
    removed = "removed"


class OfferStatus(enum.StrEnum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"
    withdrawn = "withdrawn"
    completed = "completed"


def _enum(cls):
    return Enum(cls, name=cls.__name__.lower(), values_callable=lambda e: [m.value for m in e])


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)      # stored lower-case
    name: Mapped[str] = mapped_column(String(80))
    hostel: Mapped[str] = mapped_column(String(60), default="")
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[Category] = mapped_column(_enum(Category))
    condition: Mapped[Condition] = mapped_column(_enum(Condition))
    price: Mapped[int]                                                # whole rupees
    status: Mapped[ListingStatus] = mapped_column(_enum(ListingStatus), default=ListingStatus.active)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    search: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("setweight(to_tsvector('english', title), 'A') || "
                 "setweight(to_tsvector('english', description), 'B')", persisted=True),
        deferred=True)

    seller: Mapped[User] = relationship(lazy="joined")
    images: Mapped[list["Image"]] = relationship(
        order_by="Image.position", lazy="selectin", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("price >= 0 AND price <= 1000000", name="price_range"),
        Index("ix_listings_search", "search", postgresql_using="gin"),
        # the browse page only ever reads active rows, so the indexes only hold those
        Index("ix_listings_browse_new", text("id DESC"), postgresql_where=text("status = 'active'")),
        Index("ix_listings_browse_price", "price", "id", postgresql_where=text("status = 'active'")),
    )


class Image(Base):
    __tablename__ = "images"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(40), unique=True)
    position: Mapped[int]


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[int]
    message: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[OfferStatus] = mapped_column(_enum(OfferStatus), default=OfferStatus.pending)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    buyer: Mapped[User] = relationship(lazy="joined")
    listing: Mapped[Listing] = relationship(lazy="joined")

    __table_args__ = (
        CheckConstraint("amount > 0 AND amount <= 1000000", name="amount_range"),
        Index("uq_one_open_offer_per_buyer", "listing_id", "buyer_id", unique=True,
              postgresql_where=text("status = 'pending'")),
        Index("uq_one_deal_per_listing", "listing_id", unique=True,
              postgresql_where=text("status IN ('accepted', 'completed')")),
    )
