import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CATEGORIES, CONDITIONS, call, query, type Listing, type Page } from "../api";
import { Card, Problem } from "../parts";

/** Filters live in the address bar, so a search can be shared or bookmarked. */
export default function Browse() {
  const [params, setParams] = useSearchParams();
  const [items, setItems] = useState<Listing[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [more, setMore] = useState(false);
  const latest = useRef(0);

  const filters = {
    q: params.get("q"),
    category: params.get("category"),
    condition: params.get("condition"),
    max_price: params.get("max_price"),
    sort: params.get("sort"),
  };
  const search = query(filters);

  useEffect(() => {
    const ticket = ++latest.current; // a slow earlier search must not overwrite a newer one
    setError(null);
    call<Page>(`/listings${search}`)
      .then((p) => {
        if (ticket !== latest.current) return;
        setItems(p.items);
        setCursor(p.next_cursor);
      })
      .catch((e: Error) => ticket === latest.current && setError(e.message));
  }, [search]);

  const set = (key: string, value: string) =>
    setParams((p) => {
      if (value) p.set(key, value);
      else p.delete(key);
      return p;
    }, { replace: true });

  async function loadMore() {
    const ticket = latest.current;
    setMore(true);
    try {
      const p = await call<Page>(`/listings${query({ ...filters, cursor })}`);
      if (ticket !== latest.current) return;
      setItems((old) => [...(old ?? []), ...p.items]);
      setCursor(p.next_cursor);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setMore(false);
    }
  }

  return (
    <>
      <nav className="cats" aria-label="Categories">
        {[["", "Everything"], ...Object.entries(CATEGORIES)].map(([key, name]) => (
          <button key={key} aria-pressed={(filters.category ?? "") === key} onClick={() => set("category", key)}>
            {name}
          </button>
        ))}
      </nav>
      <div className="filters">
        <label>
          Condition
          <select value={filters.condition ?? ""} onChange={(e) => set("condition", e.target.value)}>
            <option value="">Any</option>
            {Object.entries(CONDITIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>
          Up to
          <select value={filters.max_price ?? ""} onChange={(e) => set("max_price", e.target.value)}>
            <option value="">Any price</option>
            {[500, 1000, 2500, 5000].map((p) => <option key={p} value={p}>₹{p.toLocaleString("en-IN")}</option>)}
          </select>
        </label>
        <label>
          Sort
          <select value={filters.sort ?? "newest"} onChange={(e) => set("sort", e.target.value)}>
            <option value="newest">Newest first</option>
            <option value="cheapest">Lowest price</option>
            <option value="dearest">Highest price</option>
          </select>
        </label>
      </div>
      <Problem text={error} />
      {items?.length === 0 && (
        <div className="empty">
          <h2>Nothing matches yet</h2>
          <p>Try fewer filters, or <Link to="/sell">be the first to sell one</Link>.</p>
        </div>
      )}
      <div className="grid" aria-busy={items === null}>
        {items?.map((i) => <Card key={i.id} item={i} />)}
      </div>
      {cursor && <button className="ghost wide" disabled={more} onClick={loadMore}>{more ? "Loading" : "Show more"}</button>}
    </>
  );
}
