const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

/** Calls the API and returns { status, ok, data } without throwing on HTTP errors. */
export async function api(path, { method = "GET", body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;
  try {
    const res = await fetch(`${BASE}/api${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    return { status: res.status, ok: res.ok, data };
  } catch {
    return { status: 0, ok: false, data: { detail: "Could not reach the API" } };
  }
}

/** FastAPI errors are `detail: string` or, for validation, a list of objects. */
export function errorText(data) {
  const d = data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e) => e.msg).join("; ");
  return "Something went wrong";
}
