/** Typed client for the backend. Every failure becomes an ApiError with a readable message. */
export const CATEGORIES = {
  books: "Books",
  electronics: "Electronics",
  cycles: "Cycles",
  room: "Room",
  lab: "Lab",
  sports: "Sports",
  music: "Music",
  other: "Other",
} as const;
export type Category = keyof typeof CATEGORIES;

export const CONDITIONS = { new: "Like new", good: "Good", worn: "Well used" } as const;
export type Condition = keyof typeof CONDITIONS;

export type Person = { id: number; name: string; hostel: string };
export type Me = Person & { email: string };
export type Photo = { id: number; url: string; thumb_url: string };
export type Listing = {
  id: number;
  title: string;
  description: string;
  category: Category;
  condition: Condition;
  price: number;
  status: "active" | "reserved" | "sold" | "removed";
  created_at: string;
  seller: Person;
  images: Photo[];
};
export type Offer = {
  id: number;
  amount: number;
  message: string;
  status: "pending" | "accepted" | "declined" | "withdrawn" | "completed";
  created_at: string;
  buyer: Person;
  listing: Listing;
  contact: string | null;
};
export type Page = { items: Listing[]; next_cursor: string | null };
export type Session = { access_token: string; user: Me };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const KEY = "market.token";
export const token = {
  get: () => localStorage.getItem(KEY),
  set: (t: string | null) => (t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY)),
};

/** FastAPI sends a string for its own errors and a list for validation errors. */
export function explain(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const { loc, msg } = detail[0] as { loc: (string | number)[]; msg: string };
    return `${String(loc[loc.length - 1]).replace("_", " ")}: ${msg}`;
  }
  return status >= 500 ? "The server had a problem. Try again in a minute." : `Request failed (${status})`;
}

export async function call<T>(path: string, init: { method?: string; json?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const t = token.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (init.json !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: init.method ?? "GET",
      headers,
      body: init.form ?? (init.json === undefined ? undefined : JSON.stringify(init.json)),
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection.");
  }
  const body = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, explain(res.status, body));
  return body as T;
}

export function query(params: Record<string, string | number | null | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined && v !== "") q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}
