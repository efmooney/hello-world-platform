import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, errorText } from "../api";

export default function Verify() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [state, setState] = useState({ status: token ? "working" : "error", message: token ? "" : "Missing verification token." });

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    api("/auth/verify", { method: "POST", body: { token } }).then((res) => {
      if (cancelled) return;
      setState(
        res.ok
          ? { status: "ok", message: res.data.message }
          : { status: "error", message: errorText(res.data) }
      );
    });
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <div className="card">
      <h1>Email verification</h1>
      {state.status === "working" && <p className="muted">Verifying…</p>}
      {state.status === "ok" && <p className="success">{state.message}</p>}
      {state.status === "error" && <p className="error">{state.message}</p>}
      <p><Link to="/login">Go to log in</Link></p>
    </div>
  );
}
