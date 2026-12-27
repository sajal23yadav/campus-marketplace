"""Offers and the handover.

    pending -> accepted -> completed        listing: active -> reserved -> sold
            -> declined | withdrawn
    accepted -> declined (released)         listing: reserved -> active

Every change locks the listing row first. Two sellers' tabs, or a buyer withdrawing
while the seller accepts, therefore run one after the other. The partial unique index
uq_one_deal_per_listing is the second line of defence.
"""
from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import Db
from ..models import Listing, ListingStatus, Offer, OfferStatus, User
from ..schemas import OfferIn, OfferOut
from ..security import Signed

router = APIRouter(tags=["offers"])


def view(offer: Offer, viewer: User) -> OfferOut:
    out = OfferOut.model_validate(offer)
    if offer.status in (OfferStatus.accepted, OfferStatus.completed):
        out.contact = (offer.listing.seller if viewer.id == offer.buyer_id else offer.buyer).email
    return out


def locked(db: Session, offer_id: int, user: User, role: str) -> tuple[Offer, Listing]:
    listing_id = db.scalar(select(Offer.listing_id).where(Offer.id == offer_id))
    if listing_id is None:
        raise HTTPException(404, "Offer not found")
    listing = db.scalar(select(Listing).where(Listing.id == listing_id).with_for_update(of=Listing))
    offer = db.scalar(select(Offer).where(Offer.id == offer_id))       # read after the lock
    if user.id not in (offer.buyer_id, listing.seller_id):
        raise HTTPException(404, "Offer not found")                    # do not reveal that it exists
    if user.id != (listing.seller_id if role == "seller" else offer.buyer_id):
        raise HTTPException(403, f"Only the {role} can do that")
    return offer, listing


def expect(offer: Offer, *allowed: OfferStatus) -> None:
    if offer.status not in allowed:
        raise HTTPException(409, f"This offer is already {offer.status.value}")


@router.post("/listings/{listing_id}/offers", status_code=201)
def make_offer(listing_id: int, body: OfferIn, db: Db, user: Signed) -> OfferOut:
    listing = db.scalar(select(Listing).where(Listing.id == listing_id).with_for_update(of=Listing, read=True))
    if listing is None or listing.status == ListingStatus.removed:
        raise HTTPException(404, "Listing not found")
    if listing.seller_id == user.id:
        raise HTTPException(403, "This is your own listing")
    if listing.status != ListingStatus.active:
        raise HTTPException(409, f"This item is already {listing.status.value}")
    offer = Offer(listing=listing, buyer=user, amount=body.amount, message=body.message)
    db.add(offer)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "You already have an open offer on this item") from None
    db.refresh(offer)
    return view(offer, user)


@router.get("/listings/{listing_id}/offers")
def offers_for_listing(listing_id: int, db: Db, user: Signed) -> list[OfferOut]:
    """The seller sees every offer. A buyer sees only their own."""
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(404, "Listing not found")
    stmt = select(Offer).where(Offer.listing_id == listing_id).order_by(Offer.amount.desc(), Offer.id)
    if listing.seller_id != user.id:
        stmt = stmt.where(Offer.buyer_id == user.id)
    return [view(o, user) for o in db.scalars(stmt)]


@router.get("/offers/mine")
def my_offers(db: Db, user: Signed) -> list[OfferOut]:
    rows = db.scalars(select(Offer).where(Offer.buyer_id == user.id).order_by(Offer.id.desc()))
    return [view(o, user) for o in rows]


@router.post("/offers/{offer_id}/accept")
def accept(offer_id: int, db: Db, user: Signed) -> OfferOut:
    offer, listing = locked(db, offer_id, user, "seller")
    expect(offer, OfferStatus.pending)
    if listing.status != ListingStatus.active:
        raise HTTPException(409, f"This item is already {listing.status.value}")
    offer.status, listing.status = OfferStatus.accepted, ListingStatus.reserved
    db.flush()
    return view(offer, user)


@router.post("/offers/{offer_id}/decline")
def decline(offer_id: int, db: Db, user: Signed) -> OfferOut:
    """Turns down an open offer, or releases an accepted one so the item is for sale again."""
    offer, listing = locked(db, offer_id, user, "seller")
    expect(offer, OfferStatus.pending, OfferStatus.accepted)
    if offer.status == OfferStatus.accepted:
        listing.status = ListingStatus.active
    offer.status = OfferStatus.declined
    db.flush()
    return view(offer, user)


@router.post("/offers/{offer_id}/withdraw")
def withdraw(offer_id: int, db: Db, user: Signed) -> OfferOut:
    offer, listing = locked(db, offer_id, user, "buyer")
    expect(offer, OfferStatus.pending, OfferStatus.accepted)
    if offer.status == OfferStatus.accepted:
        listing.status = ListingStatus.active
    offer.status = OfferStatus.withdrawn
    db.flush()
    return view(offer, user)


@router.post("/offers/{offer_id}/complete")
def complete(offer_id: int, db: Db, user: Signed) -> OfferOut:
    """The seller confirms the handover. Everyone still waiting gets an answer."""
    offer, listing = locked(db, offer_id, user, "seller")
    expect(offer, OfferStatus.accepted)
    offer.status, listing.status = OfferStatus.completed, ListingStatus.sold
    for other in db.scalars(select(Offer).where(Offer.listing_id == listing.id,
                                                Offer.status == OfferStatus.pending)):
        other.status = OfferStatus.declined
    db.flush()
    return view(offer, user)
