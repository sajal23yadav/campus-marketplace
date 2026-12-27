# Campus Marketplace

[![tests](https://github.com/sajal23yadav/campus-marketplace/actions/workflows/ci.yml/badge.svg)](https://github.com/sajal23yadav/campus-marketplace/actions/workflows/ci.yml)

**Buy and sell second-hand things within one campus.** FastAPI, PostgreSQL and React.

![The browse page with items, categories and price tags](docs/browse.png)

Hostel sales usually happen in group chats, where posts scroll away and two people get promised the same cycle. This gives them search, photos and one clear answer to "is it still available?"

<table>
<tr>
<td width="68%"><img src="docs/seller.png" alt="A seller comparing three offers on a bicycle"></td>
<td><img src="docs/phone-deal.png" alt="The buyer's phone after the seller accepts"></td>
</tr>
<tr>
<td>The seller compares offers and accepts one.</td>
<td>Only then do the two see each other's e-mail.</td>
</tr>
</table>

## Try it

```bash
cp .env.example .env
docker compose up --build -d --wait
docker compose exec api python seed.py      # demo listings and four demo accounts
```

Open http://localhost:8080 and sign in as `dev@example.edu` with the password `demo-password`.

## Engineering notes

**One item, one buyer.** Every change to an offer locks its listing row first, and a partial unique index allows a single accepted offer per listing even if the code is wrong. Tests fire two accepts at the same instant, and an accept against a withdrawal, on a real PostgreSQL.

**Saved before you're told.** Recent FastAPI versions commit a request's transaction *after* sending the response, so a user could see "accepted" just before the save fails. The session dependency here commits first.

**Photos can't leak your location.** Uploads are decoded, resized and re-encoded, which strips the GPS position phones embed. Fakes are refused, and a failed upload leaves no files behind.

**Search as you type.** A PostgreSQL full-text index matches word beginnings, so "calc" finds calculators. Pages continue from the last row seen instead of an offset, so new posts never cause repeats.

**Accounts.** Argon2 hashes, 12-hour tokens and a login throttle. A wrong password and an unknown e-mail get the same answer. Sign-up can be limited to your campus domain.

```mermaid
stateDiagram-v2
  [*] --> active: posted
  active --> reserved: seller accepts an offer
  reserved --> active: either side backs out
  reserved --> sold: seller confirms the handover
  active --> removed: seller takes it down
```

## Develop

```bash
# backend, needs PostgreSQL with databases "market" and "market_test"
cd backend && pip install -r requirements-dev.txt
export MARKET_JWT_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")
alembic upgrade head && uvicorn app.main:app --reload     # API docs at http://localhost:8000/docs
pytest                                                    # 45 tests

# frontend
cd frontend && npm install && npm run dev                 # http://localhost:5173
npm test
```

Settings are environment variables listed in [`backend/app/config.py`](backend/app/config.py). For example, `MARKET_EMAIL_DOMAINS='["example.edu"]'` limits who can sign up.

## Limits

- There are no payments. People pay in person when they collect.
- E-mail addresses are not verified yet, so don't rely on the domain rule alone.
- The login throttle lives in memory. Use Redis if you run more than one API process.
- The login token is kept in the browser's local storage: simple, but any script injected into the page could read it.

---
Written in December 2026 with AI assistance (Claude). The people, listings and pictures in the demo are made up.
