import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "./api";

const AuthContext = createContext(null);
const KEY = "hw_token";

function readToken() {
  try {
    return localStorage.getItem(KEY) || "";
  } catch {
    return "";
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(readToken);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(readToken()));

  const logout = useCallback(() => {
    try {
      localStorage.removeItem(KEY);
    } catch {}
    setToken("");
    setUser(null);
  }, []);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    api("/auth/me", { token }).then((res) => {
      if (cancelled) return;
      if (res.ok) setUser(res.data);
      else logout(); // expired or invalid token
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const login = useCallback(async (email, password) => {
    const res = await api("/auth/login", { method: "POST", body: { email, password } });
    if (res.ok) {
      try {
        localStorage.setItem(KEY, res.data.access_token);
      } catch {}
      setLoading(true);
      setToken(res.data.access_token);
    }
    return res;
  }, []);

  return (
    <AuthContext.Provider value={{ token, user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
