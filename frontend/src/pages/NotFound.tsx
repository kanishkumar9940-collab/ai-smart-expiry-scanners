import { Link } from "react-router-dom";

export function NotFound() {
  return (
    <div className="space-y-4 text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link to="/" className="text-primary">Return to dashboard</Link>
    </div>
  );
}

