import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ScanCard } from "../components/ScanCard";
import { ProductRecords } from "../components/ProductRecords";
import * as api from "../lib/api";

export function History() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const query = useQuery({
    queryKey: ["scans", search, status],
    queryFn: () => api.listScans(status || undefined, search || undefined),
  });
  const deletion = useMutation({
    mutationFn: api.deleteScan,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["scans"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });

  if (query.isLoading) return <p>Loading history...</p>;
  if (query.isError) return <p className="text-expired">{query.error.message}</p>;
  if (!query.data) return <p>History unavailable.</p>;

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-semibold">History</h1>
      <ProductRecords />
      <section className="space-y-5">
        <h2 className="text-xl font-semibold">Saved scans</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search product"
          className="min-h-11 rounded border px-3"
        />
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className="min-h-11 rounded border px-3"
        >
          <option value="">All statuses</option>
          <option value="EXPIRED">Expired</option>
          <option value="EXPIRING_SOON">Expiring soon</option>
          <option value="NOT_EXPIRED">Not expired</option>
          <option value="UNKNOWN">Unknown</option>
        </select>
      </div>
      {deletion.isError && <p className="text-expired">{deletion.error.message}</p>}
      {query.data.items.length === 0 ? (
        <p className="rounded bg-white p-4">No scans match these filters.</p>
      ) : (
        <div className="grid gap-3">
          {query.data.items.map((scan) => (
            <ScanCard key={scan.id} scan={scan} onDelete={deletion.mutate} />
          ))}
        </div>
      )}
      </section>
    </div>
  );
}

