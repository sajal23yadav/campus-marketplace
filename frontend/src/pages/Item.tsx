import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { CATEGORIES, CONDITIONS, call, type Listing, type Offer } from "../api";
import { useAuth } from "../auth";
import { ago, rupees } from "../format";
import { Price, Problem } from "../parts";

export default function Item() {
  const { id } = useParams();
  const { me } = useAuth();
  const [item, setItem] = useState<Listing | null>(null);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [shown, setShown] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setItem(await call<Listing>(`/listings/${id}`));
      setOffers(me ? await call<Offer[]>(`/listings/${id}/offers`) : []);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [id, me]);
  useEffect(() => void load(), [load]);

  async function act(offer: Offer, action: string) {
    setError(null);
    try {
      await call(`/offers/${offer.id}/${action}`, { method: "POST" });
    } catch (e) {
      setError((e as Error).message);
    }
    await load(); // someone else may have moved first, so always show the true state
  }

  if (!item) return <Problem text={error} />;
  const selling = me?.id === item.seller.id;
  const open = offers.find((o) => o.status === "pending" || o.status === "accepted");

  return (
    <article className="item">
      <div className="gallery">
        <div className="photo big">
          {item.images[shown] ? <img src={item.images[shown].url} alt={item.title} /> : <span className="nophoto">No photo</span>}
        </div>
        {item.images.length > 1 && (
          <div className="thumbs">
            {item.images.map((p, i) => (
              <button key={p.id} aria-label={`Photo ${i + 1}`} aria-pressed={i === shown} onClick={() => setShown(i)}>
                <img src={p.thumb_url} alt="" />
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="facts">
        <Price amount={item.price} />
        <h1>{item.title}</h1>
        <p className="meta">
          {CONDITIONS[item.condition]} · <Link to={`/?category=${item.category}`}>{CATEGORIES[item.category]}</Link> · posted {ago(item.created_at)}
        </p>
        {item.description && <p className="desc">{item.description}</p>}
        <p className="seller">
          Sold by <b>{selling ? "you" : item.seller.name}</b>
          {item.seller.hostel && <> in {item.seller.hostel}</>}
        </p>
        <Problem text={error} />
        {item.status === "sold" && <p className="note">This item has been sold.</p>}
        {selling ? (
          <SellerOffers offers={offers} act={act} />
        ) : open ? (
          <BuyerOffer offer={open} act={act} />
        ) : item.status === "active" ? (
          me ? <OfferForm item={item} done={load} /> : <Link className="primary" to="/sign-in" state={{ back: `/item/${item.id}` }}>Sign in to make an offer</Link>
        ) : item.status === "reserved" ? (
          <p className="note">Reserved for another buyer. It comes back here if the deal falls through.</p>
        ) : null}
      </div>
    </article>
  );
}

type Act = (offer: Offer, action: string) => Promise<void>;

function OfferForm({ item, done }: { item: Listing; done: () => Promise<void> }) {
  const [amount, setAmount] = useState(String(item.price || ""));
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await call(`/listings/${item.id}/offers`, { method: "POST", json: { amount: Number(amount), message } });
      await done();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="panel" onSubmit={submit}>
      <label>Your offer (₹)
        <input type="number" min={1} max={1000000} required value={amount} onChange={(e) => setAmount(e.target.value)} />
      </label>
      <label>Message to the seller <small>optional</small>
        <textarea rows={2} maxLength={300} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Where and when could you meet?" />
      </label>
      <Problem text={error} />
      <button className="primary" disabled={busy}>Send offer</button>
      <small>Pay in person when you collect. E-mail addresses are shared only if the seller accepts.</small>
    </form>
  );
}

function BuyerOffer({ offer, act }: { offer: Offer; act: Act }) {
  return (
    <div className="panel">
      {offer.status === "accepted" ? (
        <p><b>Accepted at {rupees(offer.amount)}.</b> Write to <a href={`mailto:${offer.contact}`}>{offer.contact}</a> to arrange the handover.</p>
      ) : (
        <p>You offered <b>{rupees(offer.amount)}</b> {ago(offer.created_at)}. Waiting for the seller.</p>
      )}
      <button className="ghost" onClick={() => act(offer, "withdraw")}>{offer.status === "accepted" ? "Back out" : "Withdraw offer"}</button>
    </div>
  );
}

function SellerOffers({ offers, act }: { offers: Offer[]; act: Act }) {
  const live = offers.filter((o) => ["pending", "accepted", "completed"].includes(o.status));
  const deal = live.some((o) => o.status === "accepted" || o.status === "completed");
  if (!live.length) return <p className="note">No offers yet. You'll see them here.</p>;
  return (
    <div className="offers">
      <h2>Offers</h2>
      {live.map((o) => (
        <div key={o.id} className={`offer ${o.status}`}>
          <b>{rupees(o.amount)}</b>
          <div>
            <span>{o.buyer.name}{o.buyer.hostel && `, ${o.buyer.hostel}`}</span>
            {o.message && <q>{o.message}</q>}
            {o.contact && <a href={`mailto:${o.contact}`}>{o.contact}</a>}
          </div>
          <div className="actions">
            {o.status === "pending" && !deal && <button className="primary" onClick={() => act(o, "accept")}>Accept</button>}
            {o.status === "pending" && <button className="ghost" onClick={() => act(o, "decline")}>Decline</button>}
            {o.status === "accepted" && <button className="primary" onClick={() => act(o, "complete")}>Mark as sold</button>}
            {o.status === "accepted" && <button className="ghost" onClick={() => act(o, "decline")}>Cancel deal</button>}
            {o.status === "completed" && <span className="done">Sold</span>}
          </div>
        </div>
      ))}
    </div>
  );
}
