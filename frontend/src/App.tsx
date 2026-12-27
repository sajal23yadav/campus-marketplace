import { useEffect, useState, type ReactNode } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "./auth";
import Browse from "./pages/Browse";
import Desk from "./pages/Desk";
import Item from "./pages/Item";
import Sell from "./pages/Sell";
import SignIn from "./pages/SignIn";

function SearchBox() {
  const [params] = useSearchParams();
  const { pathname } = useLocation();
  const go = useNavigate();
  const current = pathname === "/" ? params.get("q") ?? "" : "";
  const [text, setText] = useState(current);
  useEffect(() => setText(current), [current]);
  useEffect(() => {
    if (text === current) return;
    const timer = setTimeout(() => {
      const next = new URLSearchParams(pathname === "/" ? params : undefined);
      if (text) next.set("q", text);
      else next.delete("q");
      go({ pathname: "/", search: next.toString() }, { replace: pathname === "/" });
    }, 250);
    return () => clearTimeout(timer);
  }, [text]); // eslint-disable-line react-hooks/exhaustive-deps
  return <input type="search" aria-label="Search" placeholder="Search calculators, cycles, lab coats" maxLength={100} value={text} onChange={(e) => setText(e.target.value)} />;
}

function Private({ children }: { children: ReactNode }) {
  const { me, ready } = useAuth();
  const { pathname } = useLocation();
  if (!ready) return null;
  return me ? <>{children}</> : <Navigate to="/sign-in" replace state={{ back: pathname }} />;
}

export default function App() {
  const { me, signOut } = useAuth();
  return (
    <>
      <header>
        <Link to="/" className="brand"><img src="/tag.svg" alt="" />Campus Marketplace</Link>
        <SearchBox />
        <nav>
          {me ? <><Link to="/desk">{me.name.split(" ")[0]}'s desk</Link><button className="link" onClick={signOut}>Sign out</button></> : <Link to="/sign-in">Sign in</Link>}
          <Link to="/sell" className="primary">Sell something</Link>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Browse />} />
          <Route path="/item/:id" element={<Item />} />
          <Route path="/sell" element={<Private><Sell /></Private>} />
          <Route path="/desk" element={<Private><Desk /></Private>} />
          <Route path="/sign-in" element={<SignIn />} />
          <Route path="*" element={<div className="empty"><h2>That page doesn't exist</h2><Link to="/">Back to everything for sale</Link></div>} />
        </Routes>
      </main>
    </>
  );
}
