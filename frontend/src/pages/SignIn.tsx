import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth";
import { Problem } from "../parts";

export default function SignIn() {
  const { me, signIn } = useAuth();
  const { state } = useLocation();
  const [joining, setJoining] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (me) return <Navigate to={(state as { back?: string } | null)?.back ?? "/"} replace />;

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(joining ? "/auth/register" : "/auth/login", Object.fromEntries(new FormData(e.currentTarget)));
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  return (
    <form className="sheet narrow" onSubmit={submit}>
      <h1>{joining ? "Create an account" : "Sign in"}</h1>
      <label>E-mail<input name="email" type="email" required autoComplete="email" /></label>
      {joining && <label>Name<input name="name" required maxLength={80} autoComplete="name" /></label>}
      {joining && <label>Hostel <small>optional, helps buyers plan pick-up</small><input name="hostel" maxLength={60} /></label>}
      <label>Password{joining && <small> at least 10 characters</small>}
        <input name="password" type="password" required minLength={joining ? 10 : 1} autoComplete={joining ? "new-password" : "current-password"} />
      </label>
      <Problem text={error} />
      <button className="primary" disabled={busy}>{joining ? "Create account" : "Sign in"}</button>
      <button type="button" className="link" onClick={() => { setJoining(!joining); setError(null); }}>
        {joining ? "I already have an account" : "I'm new here"}
      </button>
    </form>
  );
}
