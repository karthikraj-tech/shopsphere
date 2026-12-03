import { useCallback, useEffect, useState } from "react";
import { fetchAdminAuditLogs } from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import Pagination from "../../components/Pagination";
import { EmptyState, ErrorState, ListSkeleton } from "../../components/StatusStates";
import { formatDateTime } from "../../utils/orderStatus";

export default function AdminAuditLogPage() {
  const [entityType, setEntityType] = useState("");
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ items: [], page: 1, total: 0, total_pages: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, per_page: 20 };
      if (entityType) params.entity_type = entityType;
      if (action.trim()) params.action = action.trim();
      const res = await fetchAdminAuditLogs(params);
      setData(res);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load audit logs."));
    } finally {
      setLoading(false);
    }
  }, [entityType, action, page]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-5">
      <h2 className="text-lg font-semibold text-slate-900">
        Audit Log ({data.total})
      </h2>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2">
        <select
          aria-label="Filter by entity type"
          value={entityType}
          onChange={(e) => {
            setEntityType(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All entities</option>
          <option value="product">Product</option>
          <option value="category">Category</option>
          <option value="order">Order</option>
        </select>

        <input
          type="search"
          placeholder="Exact action (e.g., product.stock_adjust)..."
          value={action}
          onChange={(e) => {
            setAction(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
      </div>

      {loading ? (
        <ListSkeleton rows={4} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadLogs} />
      ) : data.items.length === 0 ? (
        <EmptyState title="No audit logs found" />
      ) : (
        <>
          <div className="hidden overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm md:block">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Time</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Target</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((log) => (
                  <tr key={log.id} className="align-top">
                    <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">
                      {formatDateTime(log.created_at)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-800">
                      {log.actor_email || `User #${log.actor_user_id || "?"}`}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-indigo-700">
                      {log.action}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {log.entity_type} #{log.entity_id ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600 break-all">
                      {log.details ? JSON.stringify(log.details) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-3 md:hidden">
            {data.items.map((log) => (
              <div
                key={log.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-indigo-700">
                    {log.action}
                  </span>
                  <span className="text-slate-500">
                    {formatDateTime(log.created_at)}
                  </span>
                </div>
                <p className="mt-1 text-slate-700">
                  {log.actor_email || `User #${log.actor_user_id || "?"}`} •{" "}
                  {log.entity_type} #{log.entity_id ?? "—"}
                </p>
                {log.details && (
                  <pre className="mt-2 whitespace-pre-wrap break-all rounded bg-slate-50 p-2 font-mono text-[11px] text-slate-600">
                    {JSON.stringify(log.details)}
                  </pre>
                )}
              </div>
            ))}
          </div>

          <Pagination
            page={data.page}
            totalPages={data.total_pages}
            onPageChange={setPage}
          />
        </>
      )}
    </div>
  );
}
