import { Link } from "react-router-dom";
import { CONDITIONS, type Listing } from "./api";
import { rupees } from "./format";

export const Price = ({ amount }: { amount: number }) => <span className="price">{rupees(amount)}</span>;

export function Card({ item }: { item: Listing }) {
  return (
    <Link to={`/item/${item.id}`} className="card">
      <div className="photo">
        {item.images[0] ? <img src={item.images[0].thumb_url} alt="" loading="lazy" /> : <span className="nophoto">No photo</span>}
        <Price amount={item.price} />
        {item.status !== "active" && <span className="state">{item.status}</span>}
      </div>
      <h3>{item.title}</h3>
      <p>
        {CONDITIONS[item.condition]}
        {item.seller.hostel && `, ${item.seller.hostel}`}
      </p>
    </Link>
  );
}

export const Problem = ({ text }: { text: string | null }) =>
  text ? <p className="problem" role="alert">{text}</p> : null;
