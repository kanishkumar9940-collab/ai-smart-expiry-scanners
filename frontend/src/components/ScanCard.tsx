import { formatDate } from "../lib/format";
import type { Scan } from "../types/scan";
import { StatusBadge } from "./StatusBadge";

interface Props {
  scan: Scan;
  onDelete?: (id: string) => void;
}

export function ScanCard({ scan, onDelete }: Props) {
  return (
    <article id={`scan-${scan.id}`} tabIndex={-1} className="rounded-xl bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold">{scan.product_name}</h3>
          <p className="text-sm text-slate-600">
            Expiry: {formatDate(scan.expiry_date)} · {scan.category}
          </p>
        </div>
        <StatusBadge status={scan.status} />
      </div>
      {onDelete && (
        <button
          onClick={() => onDelete(scan.id)}
          className="mt-4 min-h-11 text-sm text-expired"
        >
          Delete
        </button>
      )}
    </article>
  );
}

