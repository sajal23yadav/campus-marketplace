from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, computed_field

from .models import Category, Condition, ListingStatus, OfferStatus

Text = Annotated[str, StringConstraints(strip_whitespace=True)]
Rupees = Annotated[int, Field(ge=0, le=1_000_000)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Register(BaseModel):
    email: EmailStr
    name: Text = Field(min_length=1, max_length=80)
    hostel: Text = Field(default="", max_length=60)
    password: str = Field(min_length=10, max_length=128)


class Person(Out):
    """What other students may see. Contact details appear only once a deal is agreed."""
    id: int
    name: str
    hostel: str


class Me(Person):
    email: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Me


class ImageOut(Out):
    id: int
    key: str

    @computed_field
    @property
    def url(self) -> str:
        return f"/media/{self.key}.webp"

    @computed_field
    @property
    def thumb_url(self) -> str:
        return f"/media/{self.key}_thumb.webp"


class ListingIn(BaseModel):
    title: Text = Field(min_length=3, max_length=100)
    description: Text = Field(default="", max_length=2000)
    category: Category
    condition: Condition
    price: Rupees


class ListingEdit(BaseModel):
    title: Text | None = Field(default=None, min_length=3, max_length=100)
    description: Text | None = Field(default=None, max_length=2000)
    category: Category | None = None
    condition: Condition | None = None
    price: Rupees | None = None


class ListingOut(Out):
    id: int
    title: str
    description: str
    category: Category
    condition: Condition
    price: int
    status: ListingStatus
    created_at: datetime
    seller: Person
    images: list[ImageOut]


class Page(BaseModel):
    items: list[ListingOut]
    next_cursor: str | None


class OfferIn(BaseModel):
    amount: int = Field(gt=0, le=1_000_000)
    message: Text = Field(default="", max_length=300)


class OfferOut(Out):
    id: int
    amount: int
    message: str
    status: OfferStatus
    created_at: datetime
    buyer: Person
    listing: ListingOut
    contact: str | None = None   # the other side's e-mail, after acceptance
