import io

import pytest
from PIL import Image

from app.config import get_settings


def titles(r):
    assert r.status_code == 200, r.text
    return [i["title"] for i in r.json()["items"]]


def test_browse_is_public_and_newest_first(api, seller):
    seller.sell("Old lamp"), seller.sell("New lamp")
    assert titles(api.get("/api/listings")) == ["New lamp", "Old lamp"]


def test_search_matches_word_starts_stems_and_descriptions(api, seller):
    seller.sell("Casio scientific calculator")
    seller.sell("Hero Sprint bicycle", category="cycles", description="New tyres, two locks")
    assert titles(api.get("/api/listings?q=calc")) == ["Casio scientific calculator"]
    assert titles(api.get("/api/listings?q=tyre")) == ["Hero Sprint bicycle"]
    assert titles(api.get("/api/listings?q=casio bicycle")) == []
    assert titles(api.get("/api/listings?q=cycle")) == ["Hero Sprint bicycle"]      # by category


@pytest.mark.parametrize("q", ["'", "a & | !", "(((", "%_%", ":*", "'; DROP TABLE users;--"])
def test_search_survives_any_input(api, seller, q):
    seller.sell()
    assert api.get("/api/listings", params={"q": q}).status_code == 200


def test_filters_combine(api, seller):
    seller.sell("Cheap cycle", 900, "cycles")
    seller.sell("Dear cycle", 5000, "cycles")
    seller.sell("Cheap lamp", 200, "room")
    r = api.get("/api/listings", params={"category": "cycles", "max_price": 1000})
    assert titles(r) == ["Cheap cycle"]


@pytest.mark.parametrize("sort", ["newest", "cheapest", "dearest"])
def test_paging_visits_every_item_once_even_with_equal_prices(api, seller, sort):
    made = [seller.sell(f"Item {i}", price=[100, 100, 300][i % 3]) for i in range(11)]
    seen, cursor = [], None
    while True:
        r = api.get("/api/listings", params={"sort": sort, "limit": 4} | ({"cursor": cursor} if cursor else {}))
        seen += [(i["price"], i["id"]) for i in r.json()["items"]]
        cursor = r.json()["next_cursor"]
        if cursor is None:
            break
    assert sorted(i for _, i in seen) == made
    want = {"newest": sorted(seen, key=lambda s: -s[1]), "cheapest": sorted(seen),
            "dearest": sorted(seen, reverse=True)}[sort]
    assert seen == want


def test_bad_cursor(api):
    assert api.get("/api/listings?cursor=zzz").status_code == 422


def test_only_the_seller_can_change_a_listing(api, seller, buyer):
    item = seller.sell()
    url = f"/api/listings/{item}"
    assert api.patch(url, json={"price": 1}).status_code == 401
    assert api.patch(url, json={"price": 1}, headers=buyer.headers).status_code == 403
    assert api.delete(url, headers=buyer.headers).status_code == 403
    assert api.patch(url, json={"price": 650}, headers=seller.headers).json()["price"] == 650
    assert api.delete(url, headers=seller.headers).status_code == 204
    assert api.get(url).status_code == 404


def test_seller_email_is_not_public(api, seller):
    seller.sell()
    assert seller.email not in api.get("/api/listings").text


def upload(student, item, *files):
    return student.post(f"/listings/{item}/images", files=[("files", f) for f in files])


def test_photo_is_resized_and_loses_its_gps_position(seller, photo):
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (28.0, 21.0, 30.0)}            # GPS block
    raw = photo((3000, 2000), exif=exif)
    assert Image.open(io.BytesIO(raw)).getexif().get_ifd(0x8825)
    r = upload(seller, seller.sell(), ("a.jpg", raw, "image/jpeg"))
    assert r.status_code == 201
    saved = Image.open(get_settings().media_dir / r.json()["images"][0]["url"].split("/")[-1])
    assert max(saved.size) == 1600 and saved.format == "WEBP" and not saved.getexif()


def test_fakes_and_oversized_files_are_refused_and_leave_nothing_behind(seller, photo):
    item = seller.sell()
    good = ("a.png", photo(fmt="PNG"), "image/png")
    assert upload(seller, item, good, ("b.jpg", b"<script>", "image/jpeg")).status_code == 415
    assert upload(seller, item, ("c.svg", b"<svg onload=alert(1)>", "image/svg+xml")).status_code == 415
    assert upload(seller, item, ("d.jpg", b"0" * (5 * 1024 * 1024 + 1), "image/jpeg")).status_code == 413
    assert upload(seller, item, *[good] * 6).status_code == 422
    media = get_settings().media_dir
    assert not media.exists() or not list(media.iterdir())


def test_photo_can_be_deleted(api, seller, photo):
    item = seller.sell()
    img = upload(seller, item, ("a.jpg", photo(), "image/jpeg")).json()["images"][0]
    assert api.delete(f"/api/listings/{item}/images/{img['id']}", headers=seller.headers).status_code == 204
    assert not list(get_settings().media_dir.iterdir())
