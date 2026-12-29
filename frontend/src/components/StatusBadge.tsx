import type { ScanStatus } from "../types/scan";

const labels: Record<ScanStatus, string> = {
  EXPIRED: "Expired",
  EXPIRING_SOON: "Expiring soon",
  NOT_EXPIRED: "Not expired (by printed date)",
  UNKNOWN: "Unknown",
};

const colours: Record<ScanStatus, string> = {
  EXPIRED: "bg-expired text-white",
  EXPIRING_SOON: "bg-soon text-white",
  NOT_EXPIRED: "bg-success text-white",
  UNKNOWN: "bg-unknown text-white",
};

export function StatusBadge({ status }: { status: ScanStatus }) {
  return (
    <span className={`inline-flex rounded-full px-3 py-1 text-sm ${colours[status]}`}>
      <svg viewBox="0 0 24 24" aria-hidden="true" className="mr-1 h-4 w-4 fill-current">
        <path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm-1 15-4-4 1.4-1.4 2.6 2.6 5.6-5.6L18 10l-7 7Z" />
      </svg>
      {labels[status]}
    </span>
  );
}

