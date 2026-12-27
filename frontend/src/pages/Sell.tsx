import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { CATEGORIES, CONDITIONS, call, type Listing } from "../api";
import { Problem } from "../parts";

const MAX_PHOTOS = 5;
const MAX_MB = 5;

export default function Sell() {
  const go = useNavigate();
  const [photos, setPhotos] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const previews = useMemo(() => photos.map((f) => URL.createObjectURL(f)), [photos]);
  useEffect(() => () => previews.forEach((u) => URL.revokeObjectURL(u)), [previews]);

  function add(files: FileList | null) {
    const next = [...photos, ...Array.from(files ?? [])];
    const large = next.find((f) => f.size > MAX_MB * 1024 * 1024);
    if (large) return setError(`${large.name} is over ${MAX_MB} MB`);
    if (next.length > MAX_PHOTOS) return setError(`Up to ${MAX_PHOTOS} photos`);
    setError(null);
    setPhotos(next);
  }

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    let made: Listing | null = null;
    try {
      made = await call<Listing>("/listings", {
        method: "POST",
        json: {
          title: f.get("title"), description: f.get("description"), category: f.get("category"),
          condition: f.get("condition"), price: Number(f.get("price")),
        },
      });
      if (photos.length) {
        const form = new FormData();
        photos.forEach((p) => form.append("files", p));
        await call(`/listings/${made.id}/images`, { method: "POST", form });
      }
      go(`/item/${made.id}`);
    } catch (err) {
      const text = (err as Error).message;
      // don't leave a listing without its photos behind, or a second try would post it twice
      if (made) await call(`/listings/${made.id}`, { method: "DELETE" }).catch(() => undefined);
      setError(text);
      setBusy(false);
    }
  }

  return (
    <form className="sheet" onSubmit={submit}>
      <h1>Sell something</h1>
      <div className="drop">
        {previews.map((u, i) => (
          <button type="button" key={u} aria-label={`Remove photo ${i + 1}`} onClick={() => setPhotos(photos.filter((_, n) => n !== i))}>
            <img src={u} alt="" /><span>Remove</span>
          </button>
        ))}
        {photos.length < MAX_PHOTOS && (
          <label className="add">Add photos
            <input type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
          </label>
        )}
      </div>
      <label>What is it?<input name="title" required minLength={3} maxLength={100} placeholder="Casio fx-991 calculator" /></label>
      <div className="row">
        <label>Price (₹)<input name="price" type="number" required min={0} max={1000000} placeholder="0 to give it away" /></label>
        <label>Category<select name="category" required defaultValue="">
          <option value="" disabled>Choose</option>
          {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
        <label>Condition<select name="condition" defaultValue="good">
          {Object.entries(CONDITIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
      </div>
      <label>Description<textarea name="description" rows={4} maxLength={2000} placeholder="Age, faults, what's included" /></label>
      <Problem text={error} />
      <button className="primary" disabled={busy}>{busy ? "Posting" : "Post it"}</button>
    </form>
  );
}
