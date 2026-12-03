import {
  ORDER_STATUS_META,
  ORDER_TIMELINE_STEPS,
  formatDateTime,
} from "../utils/orderStatus";

export default function OrderTimeline({ currentStatus, history = [] }) {
  const isCancelled = currentStatus === "cancelled";
  const currentIdx = ORDER_TIMELINE_STEPS.indexOf(currentStatus);

  return (
    <div className="space-y-6">
      {!isCancelled && (
        <ol className="grid grid-cols-2 gap-2 sm:grid-cols-5">
          {ORDER_TIMELINE_STEPS.map((step, idx) => {
            const done = currentIdx >= idx;
            const active = currentIdx === idx;
            const label = ORDER_STATUS_META[step]?.label || step;
            return (
              <li
                key={step}
                className={`rounded-lg border px-3 py-2 text-center text-xs font-medium ${
                  active
                    ? "border-indigo-600 bg-indigo-50 text-indigo-800"
                    : done
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-slate-200 bg-slate-50 text-slate-500"
                }`}
              >
                {label}
              </li>
            );
          })}
        </ol>
      )}

      <div>
        <h3 className="text-sm font-semibold text-slate-900">Status History</h3>
        {history.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No history events recorded.</p>
        ) : (
          <ol className="mt-3 space-y-4 border-l-2 border-indigo-200 pl-4">
            {history.map((event) => {
              const meta = ORDER_STATUS_META[event.to_status] || {
                label: event.to_status,
                badge: "bg-slate-100 text-slate-700 border-slate-200",
              };
              return (
                <li key={event.id} className="relative">
                  <span
                    className={`absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-white ${
                      event.to_status === "cancelled"
                        ? "bg-rose-600"
                        : "bg-indigo-600"
                    }`}
                  />
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${meta.badge}`}
                    >
                      {meta.label}
                    </span>
                    <span className="text-xs text-slate-500">
                      {formatDateTime(event.created_at)}
                    </span>
                  </div>
                  {event.note && (
                    <p className="mt-1 text-sm text-slate-700">{event.note}</p>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </div>
  );
}
