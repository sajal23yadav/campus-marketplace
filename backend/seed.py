"""Fill an empty database with demo students, listings and offers: python seed.py

Every person and address here is invented. All demo accounts use the password below.
"""
import sys
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import images
from app.db import engine
from app.models import Image, Listing, ListingStatus, Offer, OfferStatus, User
from app.security import hash_password

PASSWORD = "demo-password"
PEOPLE = [("Asha Menon", "Ganga"), ("Bilal Khan", "Kaveri"),
          ("Chitra Rao", "Narmada"), ("Dev Patel", "Krishna")]
# seller, picture, title, category, condition, price, description
ITEMS = [
    (0, "bat", "Kashmir willow cricket bat, size 6", "sports", "worn", 650,
     "Knocked in and oiled. One season old."),
    (1, "chair", "Study chair with wheels", "room", "good", 1400, "Gas lift works. Small mark on the back."),
    (2, "labcoat", "Lab coat, medium", "lab", "good", 180, "Washed. Used for one semester of chemistry."),
    (3, "guitar", "Acoustic guitar with bag", "music", "good", 3800, "New strings last month. Includes a capo."),
    (0, "fan", "Table fan, three speeds", "room", "good", 750, "Quiet on the lowest speed."),
    (1, "headphones", "Over-ear headphones, wired", "electronics", "good", 900, "Pads replaced this year."),
    (2, "kettle", "Electric kettle, 1.5 litre", "room", "good", 450, "Descaled. Switches itself off."),
    (3, "books", "First-year textbook set, 4 books", "books", "worn", 1100,
     "Notes in pencil. Will not split the set."),
    (1, "lamp", "Desk lamp with a jointed arm", "room", "new", 520, "Bought twice by mistake. Box included."),
    (0, "calculator", "Scientific calculator", "electronics", "good", 700, "All keys work. Exam-approved model."),
    (3, "cycle", "21-gear bicycle, red", "cycles", "good", 4200,
     "Serviced in November: new brake pads and chain. Comes with a lock and a pump.\n"
     "You can ride it before you decide."),
]


def main() -> None:
    with Session(engine(), expire_on_commit=False) as db, db.begin():
        if db.scalar(select(User.id).limit(1)):
            sys.exit("The database already has users, so nothing was changed.")
        password = hash_password(PASSWORD)
        users = [User(name=n, hostel=h, email=f"{n.split()[0].lower()}@example.edu", password_hash=password)
                 for n, h in PEOPLE]
        db.add_all(users)
        made = {}
        for seller, picture, title, category, condition, price, description in ITEMS:
            raw = (Path(__file__).parent / "demo" / f"{picture}.webp").read_bytes()
            made[picture] = Listing(seller=users[seller], title=title, category=category, condition=condition,
                                    price=price, description=description,
                                    images=[Image(key=images.store(UploadFile(BytesIO(raw))), position=0)])
            db.add(made[picture])
            db.flush()                                     # keeps the newest-first order stable
        db.add_all([
            Offer(listing=made["cycle"], buyer=users[0], amount=4000, message="Can collect today after 6."),
            Offer(listing=made["cycle"], buyer=users[1], amount=3700, message="Free on Saturday morning."),
            Offer(listing=made["cycle"], buyer=users[2], amount=3500),
            Offer(listing=made["guitar"], buyer=users[0], amount=3600, status=OfferStatus.accepted),
        ])
        made["guitar"].status = ListingStatus.reserved
    print(f"{len(ITEMS)} listings. Sign in as {', '.join(u.email for u in users)} with password {PASSWORD!r}")


if __name__ == "__main__":
    main()
