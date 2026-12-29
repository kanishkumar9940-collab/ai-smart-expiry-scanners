import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../lib/auth";

export function ProtectedRoute() {
  const auth = useAuth();
  if (auth.status === "checking") {
    return <p role="status">Checking your session...</p>;
  }
  if (auth.status === "error") {
    return (
      <section role="alert" className="space-y-3">
        <p>{auth.error}</p>
        <button
          type="button"
          onClick={() => void auth.retrySession()}
          className="min-h-11 rounded-lg border border-primary px-4 text-primary"
        >
          Retry
        </button>
      </section>
    );
  }
  return auth.authenticated ? <Outlet /> : <Navigate to="/login" replace />;
}

