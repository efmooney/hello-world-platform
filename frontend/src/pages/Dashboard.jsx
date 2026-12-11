import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../AuthContext.jsx";

export default function Dashboard() {
  const { token, user } = useAuth();
  const [name, setName] = useState("Cloudflare");
  const [greeting, setGreeting] = useState("Howdy");
  const [result, setResult] = useState(null);

  async function call(label, path, options = {}) {
    setResult({ label, pending: true });
    const res = await api(path, options);
    setResult({ label, status: res.status, data: res.data });
  }

  const endpoints = [
    { label: "GET /api/hello", access: "public", run: () => call("GET /api/hello", "/hello") },
    {
      label: `GET /api/hello/greet/${name || "…"}`,
      access: "public",
      run: () => call(`GET /api/hello/greet/${name}`, `/hello/greet/${encodeURIComponent(name)}`),
      input: <input value={name} onChange={(e) => setName(e.target.value)} aria-label="Name" />,
    },
    { label: "GET /api/hello/me", access: "login", run: () => call("GET /api/hello/me", "/hello/me", { token }) },
    {
      label: "POST /api/hello/custom",
      access: "login",
      run: () => call("POST /api/hello/custom", "/hello/custom", { method: "POST", body: { greeting }, token }),
      input: <input value={greeting} onChange={(e) => setGreeting(e.target.value)} aria-label="Greeting" maxLength={40} />,
    },
    { label: "GET /api/hello/admin", access: "admin", run: () => call("GET /api/hello/admin", "/hello/admin", { token }) },
  ];

  return (
    <div className="dash">
      <h1>Hello, {user?.display_name || user?.email}</h1>
      <p className="muted">
        Signed in as <strong>{user?.email}</strong> · role: <strong>{user?.role}</strong>. Try each API:
      </p>
      <ul className="endpoints">
        {endpoints.map((ep) => (
          <li key={ep.label}>
            <div className="row">
              <code>{ep.label}</code>
              <span className={`tag ${ep.access}`}>{ep.access}</span>
            </div>
            <div className="row">
              {ep.input}
              <button onClick={ep.run}>Call</button>
            </div>
          </li>
        ))}
      </ul>
      {result && (
        <pre className={result.status >= 400 || result.status === 0 ? "out bad" : "out"}>
          {result.pending
            ? `${result.label}\n…`
            : `${result.label}\nHTTP ${result.status}\n${JSON.stringify(result.data, null, 2)}`}
        </pre>
      )}
    </div>
  );
}
