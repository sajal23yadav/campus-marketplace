import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { explain, query, token, type Listing } from "./api";
import { AuthProvider } from "./auth";
import { ago, rupees } from "./format";

describe("helpers", () => {
  it("formats prices the Indian way", () => {
    expect(rupees(125000)).toBe("₹1,25,000");
    expect(rupees(0)).toBe("Free");
  });
  it("says how long ago", () => {
    const now = Date.parse("2026-01-10T12:00:00Z");
    expect(ago("2026-01-10T11:58:00Z", now)).toBe("2 min ago");
    expect(ago("2026-01-09T11:00:00Z", now)).toBe("yesterday");
    expect(ago("2026-01-10T12:00:09Z", now)).toBe("just now");
  });
  it("leaves empty filters out of the address", () => {
    expect(query({ q: "a b", category: null, sort: "" })).toBe("?q=a+b");
  });
  it("turns validation errors into a sentence", () => {
    expect(explain(422, { detail: [{ loc: ["body", "price"], msg: "must be 0 or more" }] })).toBe("price: must be 0 or more");
    expect(explain(502, null)).toMatch(/server had a problem/);
  });
});

const lamp: Listing = {
  id: 7, title: "Desk lamp", description: "", category: "room", condition: "good", price: 250, status: "active",
  created_at: new Date().toISOString(), seller: { id: 2, name: "Asha", hostel: "Ganga" }, images: [],
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

describe("pages", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  const open = (at: string) =>
    render(<MemoryRouter initialEntries={[at]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
  beforeEach(() => { fetchMock = vi.fn(); vi.stubGlobal("fetch", fetchMock); });
  afterEach(() => { cleanup(); token.set(null); vi.unstubAllGlobals(); });

  it("searches as you type and keeps the category", async () => {
    fetchMock.mockImplementation(async () => json({ items: [lamp], next_cursor: null }));
    open("/?category=room");
    await screen.findByText("Desk lamp");
    await userEvent.type(screen.getByRole("searchbox"), "lamp");
    await waitFor(() => expect(fetchMock).toHaveBeenLastCalledWith("/api/listings?q=lamp&category=room", expect.anything()));
  });

  it("sends visitors to sign in before selling", async () => {
    open("/sell");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  });

  it("shows the true state when someone else got there first", async () => {
    token.set("t");
    let taken = false;
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      if (url === "/api/auth/me") return json({ id: 9, name: "Bilal", hostel: "", email: "b@example.edu" });
      if (init?.method === "POST") { taken = true; return json({ detail: "This item is already reserved" }, 409); }
      if (url.endsWith("/offers")) return json([]);
      return json({ ...lamp, status: taken ? "reserved" : "active" });
    });
    open("/item/7");
    await userEvent.click(await screen.findByRole("button", { name: "Send offer" }));
    expect((await screen.findByRole("alert")).textContent).toBe("This item is already reserved");
  });
});
