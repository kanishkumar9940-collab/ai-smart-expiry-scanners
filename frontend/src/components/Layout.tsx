import { Link, Outlet } from "react-router-dom";

import { useAuth } from "../lib/auth";

export function Layout() {
  const auth = useAuth();

  return (
    <div className="min-h-screen bg-background text-text">
      <header className="border-b bg-white">
        <nav className="mx-auto flex max-w-5xl flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
          <Link to="/" className="inline-flex min-h-11 items-center font-semibold text-primary">
            Expiry Scanner
          </Link>
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-sm sm:gap-4">
            <Link to="/" className="inline-flex min-h-11 items-center px-1">Dashboard</Link>
            <Link to="/scan" className="inline-flex min-h-11 items-center px-1">Scan</Link>
            <Link to="/history" className="inline-flex min-h-11 items-center px-1">History</Link>
            <Link to="/chat" className="inline-flex min-h-11 items-center px-1">Smart Inventory</Link>
            <button
              onClick={() => void auth.logout()}
              className="min-h-11 px-1 text-expired"
            >
              Logout
            </button>
          </div>
        </nav>
        {auth.error && <p role="alert" className="mx-auto max-w-5xl px-4 pb-2 text-expired">{auth.error}</p>}
      </header>
      <main className="mx-auto max-w-5xl p-4">
        <Outlet />
      </main>
    </div>
  );
}

