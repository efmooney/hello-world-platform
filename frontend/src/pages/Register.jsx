import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";

export default function Register() {
  const [form, setForm] = useState({ display_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [done, setDone] = useState(null);
  const [busy, setBusy] = useState(false);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const res = await api("/auth/register", { method: "POST", body: form });
    setBusy(false);
    if (res.ok) setDone(res.data);
    else setError(errorText(res.data));
  }

  if (done) {
    return (
      <div className="card">
        <h1>Check your email</h1>
        <p>{done.message}</p>
        {/* Only present when the API runs with EXPOSE_VERIFICATION_TOKEN=true (dev). */}
        {done.verification_token && (
          <p className="note">
            Dev mode: <Link to={`/verify?token=${done.verification_token}`}>verify this account now</Link>
          </p>
        )}
        <p className="muted"><Link to="/login">Back to log in</Link></p>
      </div>
    );
  }

  return (
    <form className="card" onSubmit={submit}>
      <h1>Create account</h1>
      <label>Name
        <input value={form.display_name} onChange={set("display_name")} maxLength={50} autoComplete="name" />
      </label>
      <label>Email
        <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
      </label>
      <label>Password <span className="muted">(10+ characters)</span>
        <input type="password" value={form.password} onChange={set("password")} required minLength={10} autoComplete="new-password" />
      </label>
      {error && <p className="error">{error}</p>}
      <button disabled={busy}>{busy ? "Creating…" : "Register"}</button>
      <p className="muted">Already registered? <Link to="/login">Log in</Link></p>
    </form>
  );
}
