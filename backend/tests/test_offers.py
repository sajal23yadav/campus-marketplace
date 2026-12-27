from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest


def status(api, item):
    return api.get(f"/api/listings/{item}").json()["status"]


def test_the_whole_sale(api, seller, buyer, rival):
    item = seller.sell()
    won, waiting = buyer.offer(item, 600), rival.offer(item, 550)
    r = seller.post(f"/offers/{won}/accept").json()
    assert r["status"] == "accepted" and r["contact"] == buyer.email
    assert status(api, item) == "reserved"
    assert buyer.get("/offers/mine").json()[0]["contact"] == seller.email
    assert seller.post(f"/offers/{won}/complete").json()["status"] == "completed"
    assert status(api, item) == "sold"
    assert rival.get("/offers/mine").json()[0] | {"id": waiting, "status": "declined", "contact": None} \
        == rival.get("/offers/mine").json()[0]
    assert api.get("/api/listings").json()["items"] == []


def test_contact_stays_hidden_until_a_deal(seller, buyer):
    item = seller.sell()
    buyer.offer(item)
    assert buyer.email not in seller.get(f"/listings/{item}/offers").text
    assert seller.email not in buyer.get("/offers/mine").text


def test_buyers_cannot_see_each_others_offers(seller, buyer, rival):
    item = seller.sell()
    buyer.offer(item, 600), rival.offer(item, 650)
    assert [o["amount"] for o in seller.get(f"/listings/{item}/offers").json()] == [650, 600]
    assert [o["amount"] for o in buyer.get(f"/listings/{item}/offers").json()] == [600]


@pytest.mark.parametrize("who, action", [("seller", "decline"), ("buyer", "withdraw")])
def test_a_fallen_through_deal_puts_the_item_back_on_sale(api, seller, buyer, who, action):
    item = seller.sell()
    offer = buyer.offer(item)
    seller.post(f"/offers/{offer}/accept")
    actor = {"seller": seller, "buyer": buyer}[who]
    assert actor.post(f"/offers/{offer}/{action}").status_code == 200
    assert status(api, item) == "active"
    buyer.offer(item, 500)                                    # and they can try again


def test_who_may_do_what(seller, buyer, rival):
    item = seller.sell()
    offer = buyer.offer(item)
    assert seller.post(f"/listings/{item}/offers", json={"amount": 1}).status_code == 403
    assert buyer.post(f"/offers/{offer}/accept").status_code == 403
    assert seller.post(f"/offers/{offer}/withdraw").status_code == 403
    assert rival.post(f"/offers/{offer}/withdraw").status_code == 404
    assert seller.post(f"/offers/{offer}/complete").status_code == 409
    assert buyer.post(f"/listings/{item}/offers", json={"amount": 5}).status_code == 409


def at_once(*calls):
    gate = Barrier(len(calls))

    def go(call):
        gate.wait()
        return call().status_code
    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(pool.map(go, calls))


@pytest.mark.parametrize("attempt", range(5))
def test_two_accepts_at_once_give_exactly_one_deal(api, seller, buyer, rival, attempt):
    item = seller.sell()
    a, b = buyer.offer(item), rival.offer(item)
    assert at_once(lambda: seller.post(f"/offers/{a}/accept"),
                   lambda: seller.post(f"/offers/{b}/accept")) == [200, 409]
    assert sorted(o["status"] for o in seller.get(f"/listings/{item}/offers").json()) == ["accepted", "pending"]


@pytest.mark.parametrize("attempt", range(5))
def test_accept_racing_withdraw_never_reserves_for_a_buyer_who_left(api, seller, buyer, attempt):
    item = seller.sell()
    offer = buyer.offer(item)
    at_once(lambda: seller.post(f"/offers/{offer}/accept"), lambda: buyer.post(f"/offers/{offer}/withdraw"))
    assert buyer.get("/offers/mine").json()[0]["status"] == "withdrawn"
    assert status(api, item) == "active"


def test_double_click_makes_one_offer(seller, buyer):
    item = seller.sell()
    def send():
        return buyer.post(f"/listings/{item}/offers", json={"amount": 100})
    assert at_once(send, send) == [201, 409]


def test_health(api):
    assert api.get("/api/health").json() == {"ok": True}
