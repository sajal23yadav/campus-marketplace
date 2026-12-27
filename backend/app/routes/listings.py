import base64
import enum
import json
import re
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, UploadFile
from sqlalchemy import func, or_, select, tuple_
from sqlalchemy.orm import Session

from .. import images
from ..config import get_settings
from ..db import Db
from ..models import Category, Condition, Image, Listing, ListingStatus, Offer, OfferStatus, User
from ..schemas import ListingEdit, ListingIn, ListingOut, Page
from ..security import Signed

router = APIRouter(prefix="/listings", tags=["listings"])


class Sort(enum.StrEnum):
    newest = "newest"
    cheapest = "cheapest"
    dearest = "dearest"


def to_tsquery(q: str):
    """'casio calc' -> casio:* & calc:*, so results narrow as the user types.

    Only letters and digits survive, so no input can form an invalid query.
    """
    words = re.findall(r"[^\W_]+", q)[:8]
    return func.to_tsquery("english", " & ".join(f"{w}:*" for w in words)) if words else None


def encode_cursor(row: Listing) -> str:
    return base64.urlsafe_b64encode(json.dumps([row.price, row.id]).encode()).decode()


def decode_cursor(cursor: str) -> tuple[int, int]:
    try:
        price, id_ = json.loads(base64.urlsafe_b64decode(cursor))
        return int(price), int(id_)
    except (ValueError, TypeError):
        raise HTTPException(422, "Bad cursor") from None


@router.get("")
def browse(db: Db, q: Annotated[str, Query(max_length=100)] = "", category: Category | None = None,
           condition: Condition | None = None, min_price: int | None = None, max_price: int | None = None,
           sort: Sort = Sort.newest, cursor: str | None = None,
           limit: Annotated[int, Query(ge=1, le=50)] = 24) -> Page:
    """Active listings, one page at a time.

    Pages continue from the last row seen (keyset) instead of an offset, so page 200
    costs the same as page 1 and new posts never cause repeats.
    """
    stmt = select(Listing).where(Listing.status == ListingStatus.active)
    if (query := to_tsquery(q)) is not None:
        word = q.strip().lower()                          # "cyc" should also find the Cycles shelf
        shelves = [c for c in Category if len(word) > 2 and c.value.startswith(word)]
        stmt = stmt.where(or_(Listing.search.op("@@")(query), Listing.category.in_(shelves)))
    if category:
        stmt = stmt.where(Listing.category == category)
    if condition:
        stmt = stmt.where(Listing.condition == condition)
    if min_price is not None:
        stmt = stmt.where(Listing.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Listing.price <= max_price)
    at = decode_cursor(cursor) if cursor else None
    key = tuple_(Listing.price, Listing.id)
    match sort:
        case Sort.newest:
            stmt = stmt.order_by(Listing.id.desc())
            stmt = stmt.where(Listing.id < at[1]) if at else stmt
        case Sort.cheapest:
            stmt = stmt.order_by(Listing.price, Listing.id)
            stmt = stmt.where(key > at) if at else stmt
        case Sort.dearest:
            stmt = stmt.order_by(Listing.price.desc(), Listing.id.desc())
            stmt = stmt.where(key < at) if at else stmt
    rows = db.scalars(stmt.limit(limit + 1)).all()
    more = len(rows) > limit
    rows = rows[:limit]
    return Page(items=[ListingOut.model_validate(r) for r in rows],
                next_cursor=encode_cursor(rows[-1]) if more else None)


@router.get("/mine")
def mine(db: Db, user: Signed) -> list[ListingOut]:
    rows = db.scalars(select(Listing).where(Listing.seller_id == user.id, Listing.status != ListingStatus.removed)
                      .order_by(Listing.id.desc()))
    return [ListingOut.model_validate(r) for r in rows]


@router.post("", status_code=201)
def create(body: ListingIn, db: Db, user: Signed) -> ListingOut:
    row = Listing(**body.model_dump(), seller=user)
    db.add(row)
    db.flush()
    db.refresh(row)
    return ListingOut.model_validate(row)


def owned(db: Session, listing_id: int, user: User) -> Listing:
    """The caller's own listing, locked until the request ends."""
    row = db.scalar(select(Listing).where(Listing.id == listing_id).with_for_update(of=Listing))
    if row is None or row.status == ListingStatus.removed:
        raise HTTPException(404, "Listing not found")
    if row.seller_id != user.id:
        raise HTTPException(403, "Only the seller can do that")
    return row


@router.get("/{listing_id}")
def detail(listing_id: int, db: Db) -> ListingOut:
    row = db.get(Listing, listing_id)
    if row is None or row.status == ListingStatus.removed:
        raise HTTPException(404, "Listing not found")
    return ListingOut.model_validate(row)


@router.patch("/{listing_id}")
def edit(listing_id: int, body: ListingEdit, db: Db, user: Signed) -> ListingOut:
    row = owned(db, listing_id, user)
    if row.status != ListingStatus.active:
        raise HTTPException(409, "Only an active listing can be edited")
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, field, value)
    db.flush()
    return ListingOut.model_validate(row)


@router.delete("/{listing_id}", status_code=204)
def remove(listing_id: int, db: Db, user: Signed) -> None:
    row = owned(db, listing_id, user)
    if row.status != ListingStatus.active:
        raise HTTPException(409, "Release or complete the current deal first")
    row.status = ListingStatus.removed
    for offer in db.scalars(select(Offer).where(Offer.listing_id == row.id, Offer.status == OfferStatus.pending)):
        offer.status = OfferStatus.declined


@router.post("/{listing_id}/images", status_code=201)
def add_images(listing_id: int, files: list[UploadFile], db: Db, user: Signed) -> ListingOut:
    row = owned(db, listing_id, user)
    limit = get_settings().max_images
    if len(row.images) + len(files) > limit:
        raise HTTPException(422, f"A listing can have at most {limit} photos")
    keys: list[str] = []
    try:
        for f in files:
            keys.append(images.store(f))
    except HTTPException:
        for key in keys:                                  # all or nothing
            images.delete(key)
        raise
    start = max((i.position for i in row.images), default=-1) + 1
    row.images.extend(Image(key=k, position=start + n) for n, k in enumerate(keys))
    db.flush()
    return ListingOut.model_validate(row)


@router.delete("/{listing_id}/images/{image_id}", status_code=204)
def delete_image(listing_id: int, image_id: int, db: Db, user: Signed) -> None:
    row = owned(db, listing_id, user)
    image = next((i for i in row.images if i.id == image_id), None)
    if image is None:
        raise HTTPException(404, "Photo not found")
    row.images.remove(image)
    db.flush()
    images.delete(image.key)
