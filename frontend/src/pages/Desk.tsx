import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { call, type Listing, type Offer } from "../api";
import { ago, rupees } from "../format";
import { Card, Problem } from "../parts";

export default function Desk() {
  const [selling, setSelling] = useState<Listing[] | null>(null);
  const [offers, setOffers] = useState<Offer[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([call<Listing[]>("/listings/mine"), call<Offer[]>("/offers/mine")])
      .then(([a, b]) => { setSelling(a); setOffers(b); })
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <>
      <Problem text={error} />
      <h1>Your offers</h1>
      {offers?.length === 0 && <p className="note">You haven't made an offer yet. <Link to="/">Look around</Link>.</p>}
      <div className="offers">
        {offers?.map((o) => (
          <Link key={o.id} to={`/item/${o.listing.id}`} className={`offer ${o.status}`}>
            <b>{rupees(o.amount)}</b>
            <div><span>{o.listing.title}</span><small>{ago(o.created_at)}</small></div>
            <span className="done">{o.status}</span>
          </Link>
        ))}
      </div>
      <h1>Your listings</h1>
      {selling?.length === 0 && <p className="note">Nothing for sale. <Link to="/sell">Post something</Link>.</p>}
      <div className="grid">{selling?.map((i) => <Card key={i.id} item={i} />)}</div>
    </>
  );
}
