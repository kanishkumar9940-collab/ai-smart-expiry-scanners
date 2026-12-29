import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import * as api from "../lib/api";
import type { ExpiryNotification, ExpiryNotificationStatus } from "../types/scan";

const notificationGroups: Array<{
  status: ExpiryNotificationStatus;
  title: string;
  className: string;
}> = [
  {
    status: "EXPIRED",
    title: "Expired",
    className: "border-red-300 bg-red-50 text-red-900",
  },
  {
    status: "EXPIRING_WITHIN_7_DAYS",
    title: "Expiring within 7 days",
    className: "border-orange-300 bg-orange-50 text-orange-900",
  },
  {
    status: "EXPIRING_WITHIN_30_DAYS",
    title: "Expiring in 8-30 days",
    className: "border-yellow-300 bg-yellow-50 text-yellow-900",
  },
  {
    status: "VALID",
    title: "Fresh",
    className: "border-green-300 bg-green-50 text-green-900",
  },
  {
    status: "UNKNOWN",
    title: "Unknown expiry",
    className: "border-slate-300 bg-slate-50 text-slate-700",
  },
];

export function Dashboard() {
  const query = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });

  if (query.isLoading) return <p>Loading dashboard...</p>;
  if (query.isError) return <p className="text-expired">{query.error.message}</p>;
  if (!query.data) return <p>Dashboard unavailable.</p>;

  const data = query.data;
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <Link to="/scan" className="min-h-11 rounded-lg bg-primary px-5 py-3 text-white">
          Scan package
        </Link>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <Card label="Total products" value={data.total_products} />
        <Card label="Expired" value={data.expired} />
        <Card label="Expiring soon" value={data.expiring_soon} />
        <Card label="Fresh" value={data.not_expired} />
        <Card label="Unknown" value={data.unknown} />
      </div>
      <section aria-labelledby="expiry-notifications-title" className="space-y-3">
        <h2 id="expiry-notifications-title" className="text-xl font-semibold">
          Smart Expiry Notifications
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {notificationGroups.map((group) => {
            const products = data.notifications.filter(
              (notification) => notification.status === group.status,
            );
            return (
              <section
                key={group.status}
                aria-label={group.title}
                className={`rounded-xl border p-4 ${group.className}`}
              >
                <h3 className="font-semibold">
                  {group.title} ({products.length})
                </h3>
                {products.length === 0 ? (
                  <p className="mt-2 text-sm">No products in this status.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {products.map((notification) => (
                      <li key={notification.id}>
                        <ExpiryNotificationLink notification={notification} />
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            );
          })}
        </div>
      </section>
      <section className="space-y-3">
        <h2 className="text-xl font-semibold">Expiring soon</h2>
        {data.expiring_soon_items.length === 0 ? (
          <p className="rounded bg-white p-4">
            No products expiring within {data.expiring_soon_days} days.
          </p>
        ) : (
          <div className="grid gap-3">
            {data.expiring_soon_items.map((product) => (
              <article key={product.id} className="rounded-xl bg-white p-4 shadow-sm">
                <h3 className="font-semibold">{product.product_name}</h3>
                <p className="text-sm text-slate-600">
                  {[product.brand, product.category, product.quantity]
                    .filter(Boolean)
                    .join(" · ") || "Product"}
                </p>
                <p className="mt-2 text-sm">
                  Expiry / best-before: {product.expiry_date}
                </p>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function ExpiryNotificationLink({
  notification,
}: {
  notification: ExpiryNotification;
}) {
  const statusLabel =
    notificationGroups.find((group) => group.status === notification.status)?.title ??
    "Unknown";
  const daysLabel =
    notification.days_remaining === null
      ? "Days remaining: Not detected"
      : notification.days_remaining < 0
        ? `Expired ${Math.abs(notification.days_remaining)} ${
            Math.abs(notification.days_remaining) === 1 ? "day" : "days"
          } ago`
        : notification.days_remaining === 0
          ? "Expires today"
          : `${notification.days_remaining} ${
              notification.days_remaining === 1 ? "day" : "days"
            } remaining`;

  return (
    <Link
      to={`/history#${notification.record_type}-${notification.id}`}
      className="block min-h-11 rounded-lg border border-current p-3 hover:bg-white/70 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
      aria-label={`${notification.product_name}. Expiry ${
        notification.expiry_date || "not detected"
      }. ${daysLabel}`}
    >
      <span className="block font-medium">{notification.product_name}</span>
      <span className="mt-1 block text-sm">
        Category: {notification.category || "Not recorded"}
      </span>
      <span className="block text-sm">
        Quantity: {notification.quantity || "Not recorded"}
      </span>
      <span className="mt-1 block text-sm">
        Expiry: {notification.expiry_date || "Not detected"}
      </span>
      <span className="block text-sm">Status: {statusLabel}</span>
      <span className="block text-sm">{daysLabel}</span>
    </Link>
  );
}

function Card({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm">
      <p className="text-sm text-slate-600">{label}</p>
      <p className="text-3xl font-semibold">{value}</p>
    </div>
  );
}

