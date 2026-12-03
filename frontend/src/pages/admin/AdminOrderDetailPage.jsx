import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchAdminOrderDetail, updateAdminOrderStatus } from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import ConfirmModal from "../../components/ConfirmModal";
import OrderTimeline from "../../components/OrderTimeline";
import { OrderStatusBadge, PaymentStatusBadge } from "../../components/StatusBadge";
import { ErrorState, ListSkeleton } from "../../components/StatusStates";
import { useToast } from "../../context/ToastContext";
import { formatPaise } from "../../utils/currency";
import {
  ADMIN_NEXT_STATUSES,
  ORDER_STATUS_META,
  formatDateTime,
} from "../../utils/orderStatus";

export default function AdminOrderDetailPage() {
  const { orderNumber } = useParams();
  const { showToast } = useToast();

  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [nextStatus, setNextStatus] = useState("");
  const [note, setNote] = useState("");
  const [courierName, setCourierName] = useState("");
  const [trackingNumber, setTrackingNumber] = useState("");
  const [updating, setUpdating] = useState(false);
  const [confirmCancelOpen, setConfirmCancelOpen] = useState(false);

  const loadOrder = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAdminOrderDetail(orderNumber);
      setDetail(res);
      const validNext = ADMIN_NEXT_STATUSES[res.order.status] || [];
      setNextStatus(validNext[0] || "");
      setNote("");
      setCourierName(res.order.courier_name || "");
      setTrackingNumber(res.order.tracking_number || "");
    } catch (err) {
      setError(getApiErrorMessage(err, "Order not found."));
    } finally {
      setLoading(false);
    }
  }, [orderNumber]);

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  async function applyStatusUpdate() {
    if (!nextStatus) return;
    setUpdating(true);
    try {
      const payload = { status: nextStatus };
      if (note.trim()) payload.note = note.trim();
      if (nextStatus === "shipped") {
        payload.courier_name = courierName.trim();
        payload.tracking_number = trackingNumber.trim();
      }
      const res = await updateAdminOrderStatus(orderNumber, payload);
      setDetail(res);
      const validNext = ADMIN_NEXT_STATUSES[res.order.status] || [];
      setNextStatus(validNext[0] || "");
      setNote("");
      setConfirmCancelOpen(false);
      showToast(`Order marked as ${res.order.status}.`, "success");
    } catch (err) {
      showToast(getApiErrorMessage(err, "Could not update order status."), "error");
    } finally {
      setUpdating(false);
    }
  }

  function handleStatusFormSubmit(e) {
    e.preventDefault();
    if (nextStatus === "cancelled") {
      setConfirmCancelOpen(true);
      return;
    }
    applyStatusUpdate();
  }

  if (loading) return <ListSkeleton rows={4} />;
  if (error || !detail) return <ErrorState message={error || "Order not found."} onRetry={loadOrder} />;

  const { order, items, history } = detail;
  const validNextStatuses = ADMIN_NEXT_STATUSES[order.status] || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link
            to="/admin/orders"
            className="text-sm font-medium text-indigo-600 hover:underline"
          >
            ← Back to Orders
          </Link>
          <h2 className="mt-1 font-mono text-xl font-bold text-slate-900">
            {order.order_number}
          </h2>
          <p className="text-xs text-slate-500">
            Created {formatDateTime(order.created_at)}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <OrderStatusBadge status={order.status} />
          <PaymentStatusBadge status={order.payment_status} />
        </div>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">Update Order Status</h3>

        {validNextStatuses.length === 0 ? (
          <p className="mt-2 text-sm text-slate-600">
            This order is in a terminal state ({order.status}) and cannot be changed further.
          </p>
        ) : (
          <form onSubmit={handleStatusFormSubmit} className="mt-4 space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="admin-next-status"
                  className="block text-sm font-medium text-slate-700"
                >
                  Next Status (valid transitions only)
                </label>
                <select
                  id="admin-next-status"
                  value={nextStatus}
                  onChange={(e) => setNextStatus(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {validNextStatuses.map((statusKey) => (
                    <option key={statusKey} value={statusKey}>
                      {ORDER_STATUS_META[statusKey]?.label || statusKey}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="admin-status-note"
                  className="block text-sm font-medium text-slate-700"
                >
                  Note (optional)
                </label>
                <input
                  id="admin-status-note"
                  type="text"
                  maxLength={500}
                  placeholder="Optional customer-visible note"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            {nextStatus === "shipped" && (
              <div className="grid grid-cols-1 gap-4 rounded-lg border border-indigo-200 bg-indigo-50/40 p-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="admin-courier"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Courier Name (required)
                  </label>
                  <input
                    id="admin-courier"
                    type="text"
                    required
                    placeholder="e.g., Delhivery"
                    value={courierName}
                    onChange={(e) => setCourierName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label
                    htmlFor="admin-tracking"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Tracking Number (required)
                  </label>
                  <input
                    id="admin-tracking"
                    type="text"
                    required
                    placeholder="e.g., DLV-123456"
                    value={trackingNumber}
                    onChange={(e) => setTrackingNumber(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm"
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={updating}
              className={`rounded-lg px-4 py-2 text-sm font-semibold text-white disabled:opacity-60 ${
                nextStatus === "cancelled"
                  ? "bg-rose-600 hover:bg-rose-700"
                  : "bg-indigo-600 hover:bg-indigo-700"
              }`}
            >
              {updating
                ? "Updating..."
                : `Update to ${ORDER_STATUS_META[nextStatus]?.label || nextStatus}`}
            </button>
          </form>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <OrderTimeline currentStatus={order.status} history={history} />
      </section>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-sm">
          <h3 className="text-base font-semibold text-slate-900">Shipping Address</h3>
          <p className="mt-2 font-medium text-slate-900">
            {order.shipping_address.full_name} ({order.shipping_address.phone})
          </p>
          <p className="text-slate-700">
            {order.shipping_address.line1}
            {order.shipping_address.line2 ? `, ${order.shipping_address.line2}` : ""}
          </p>
          <p className="text-slate-700">
            {order.shipping_address.city}, {order.shipping_address.state} —{" "}
            {order.shipping_address.postal_code}
          </p>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-sm">
          <h3 className="text-base font-semibold text-slate-900">Amounts & Items</h3>
          <ul className="mt-2 space-y-1.5">
            {items.map((item) => (
              <li key={item.id} className="flex justify-between gap-2">
                <span className="text-slate-700">
                  {item.product_name} × {item.quantity}
                </span>
                <span className="font-medium text-slate-900">
                  {formatPaise(item.line_total_paise)}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-3 border-t border-slate-200 pt-2 flex justify-between font-bold text-slate-900">
            <span>Total (incl. {formatPaise(order.shipping_paise)} shipping)</span>
            <span>{formatPaise(order.total_paise)}</span>
          </div>
        </section>
      </div>

      <ConfirmModal
        open={confirmCancelOpen}
        title="Cancel Customer Order"
        message={`Cancel order ${order.order_number} and restore item stock?`}
        confirmLabel="Cancel Order"
        busy={updating}
        onConfirm={applyStatusUpdate}
        onCancel={() => setConfirmCancelOpen(false)}
      />
    </div>
  );
}
