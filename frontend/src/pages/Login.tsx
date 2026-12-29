import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useAuth } from "../lib/auth";

export function Login() {
  const auth = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await auth.login(email, password);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-sm space-y-5 p-6">
      <h1 className="text-2xl font-semibold">Login</h1>
      <form onSubmit={submit} className="space-y-4">
        <input
          required
          type="email"
          placeholder="Email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          className="min-h-11 w-full rounded border px-3"
        />
        <input
          required
          type="password"
          placeholder="Password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className="min-h-11 w-full rounded border px-3"
        />
        {error && <p className="text-expired">{error}</p>}
        <button
          disabled={busy}
          className="min-h-11 w-full rounded-lg bg-primary text-white disabled:opacity-60"
        >
          {busy ? "Logging in..." : "Login"}
        </button>
      </form>
      <p>
        No account? <Link to="/register" className="text-primary">Register</Link>
      </p>
    </div>
  );
}

