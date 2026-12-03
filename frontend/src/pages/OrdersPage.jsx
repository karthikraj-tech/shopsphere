import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getApiErrorMessage } from "../api/client";
import { fetchMyOrders } from "../api/orders";
import Pagination from "../components/Pagination";
import { OrderStatusBadge, PaymentStatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, ListSkeleton } from "../components/StatusStates";
import { formatPaise } from "../utils/currency";
import { formatDateTime } from "../utils/orderStatus";

export default function OrdersPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], page: 1, total: 0, total_pages: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, per_page: 10 };
      if (statusFilter) params.status = statusFilter;
      const res = await fetchMyOrders(params);
      setData(res);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load orders."));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Orders</h1>
          <p className="text-sm text-slate-600">
            View order history and live delivery status.
          </p>
        </div>

        <select
          aria-label="Filter orders by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          <option value="placed">Placed</option>
          <option value="confirmed">Confirmed</option>
          <option value="packed">Packed</option>
          <option value="shipped">Shipped</option>
          <option value="delivered">Delivered</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {loading ? (
        <ListSkeleton rows={4} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOrders} />
      ) : data.items.length === 0 ? (
        <EmptyState
          title="No orders found"
          description="You haven't placed any matching orders yet."
          actionLabel="Browse Catalog"
          actionTo="/products"
        />
      ) : (
        <>
          <div className="space-y-3">
            {data.items.map((order) => (
              <Link
                key={order.id}
                to={`/orders/${order.order_number}`}
                className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-indigo-300"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-sm font-semibold text-slate-900">
                      {order.order_number}
                    </span>
                    <span className="ml-3 text-xs text-slate-500">
                      {formatDateTime(order.created_at)}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <OrderStatusBadge status={order.status} />
                    <PaymentStatusBadge status={order.payment_status} />
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-slate-600">
                  <span>
                    Deliver to: {order.shipping_address.full_name} (
                    {order.shipping_address.city})
                  </span>
                  <span className="font-bold text-slate-900">
                    {formatPaise(order.total_paise)}
                  </span>
                </div>
              </Link>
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
