import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchAdminOrders } from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import Pagination from "../../components/Pagination";
import { OrderStatusBadge, PaymentStatusBadge } from "../../components/StatusBadge";
import { EmptyState, ErrorState, ListSkeleton } from "../../components/StatusStates";
import { formatPaise } from "../../utils/currency";
import { formatDateTime } from "../../utils/orderStatus";

export default function AdminOrdersPage() {
  const [status, setStatus] = useState("");
  const [paymentStatus, setPaymentStatus] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ items: [], page: 1, total: 0, total_pages: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, per_page: 12 };
      if (status) params.status = status;
      if (paymentStatus) params.payment_status = paymentStatus;
      if (q.trim()) params.q = q.trim();
      const res = await fetchAdminOrders(params);
      setData(res);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load orders."));
    } finally {
      setLoading(false);
    }
  }, [status, paymentStatus, q, page]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  return (
    <div className="space-y-5">
      <h2 className="text-lg font-semibold text-slate-900">
        Customer Orders ({data.total})
      </h2>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <input
          type="search"
          placeholder="Order #, customer name, phone..."
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter by order status"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All order statuses</option>
          <option value="placed">Placed</option>
          <option value="confirmed">Confirmed</option>
          <option value="packed">Packed</option>
          <option value="shipped">Shipped</option>
          <option value="delivered">Delivered</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <select
          aria-label="Filter by payment status"
          value={paymentStatus}
          onChange={(e) => {
            setPaymentStatus(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All payment statuses</option>
          <option value="unpaid">Unpaid</option>
          <option value="paid">Paid</option>
          <option value="failed">Failed</option>
          <option value="refund_review">Refund Review</option>
        </select>
      </div>

      {loading ? (
        <ListSkeleton rows={4} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOrders} />
      ) : data.items.length === 0 ? (
        <EmptyState title="No orders found" description="Try clearing the order filters." />
      ) : (
        <>
          <div className="hidden overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm md:block">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Order</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Total</th>
                  <th className="px-4 py-3">Order Status</th>
                  <th className="px-4 py-3">Payment</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((ord) => (
                  <tr key={ord.id}>
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs font-semibold text-slate-900">
                        {ord.order_number}
                      </div>
                      <div className="text-xs text-slate-500">
                        {formatDateTime(ord.created_at)}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">
                        {ord.shipping_address.full_name}
                      </div>
                      <div className="text-xs text-slate-500">
                        {ord.shipping_address.city}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {formatPaise(ord.total_paise)}
                    </td>
                    <td className="px-4 py-3">
                      <OrderStatusBadge status={ord.status} />
                    </td>
                    <td className="px-4 py-3">
                      <PaymentStatusBadge status={ord.payment_status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/admin/orders/${ord.order_number}`}
                        className="font-medium text-indigo-600 hover:underline"
                      >
                        Manage
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-3 md:hidden">
            {data.items.map((ord) => (
              <Link
                key={ord.id}
                to={`/admin/orders/${ord.order_number}`}
                className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-900">
                    {ord.order_number}
                  </span>
                  <span className="font-bold text-slate-900">
                    {formatPaise(ord.total_paise)}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-700">
                  {ord.shipping_address.full_name} — {ord.shipping_address.city}
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <OrderStatusBadge status={ord.status} />
                  <PaymentStatusBadge status={ord.payment_status} />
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
