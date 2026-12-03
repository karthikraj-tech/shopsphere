import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getApiErrorMessage } from "../api/client";
import { cancelMyOrder, fetchMyOrderDetail } from "../api/orders";
import ConfirmModal from "../components/ConfirmModal";
import OrderTimeline from "../components/OrderTimeline";
import { OrderStatusBadge, PaymentStatusBadge } from "../components/StatusBadge";
import { ErrorState, ListSkeleton } from "../components/StatusStates";
import { useToast } from "../context/ToastContext";
import { formatPaise } from "../utils/currency";
import {
  ACTIVE_ORDER_STATUSES,
  USER_CANCELLABLE_STATUSES,
  formatDateTime,
} from "../utils/orderStatus";

export default function OrderDetailPage() {
  const { orderNumber } = useParams();
  const { showToast } = useToast();

  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const loadOrder = useCallback(
    async ({ silent = false } = {}) => {
      if (!silent) setLoading(true);
      setError("");
      try {
        const res = await fetchMyOrderDetail(orderNumber);
        setDetail(res);
      } catch (err) {
        if (!silent) {
          setError(getApiErrorMessage(err, "Order not found."));
        }
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [orderNumber]
  );

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  // Refresh every 30 seconds while page is visible and order is active.
  useEffect(() => {
    const status = detail?.order?.status;
    if (!status || !ACTIVE_ORDER_STATUSES.has(status)) {
      return undefined;
    }

    const timerId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        loadOrder({ silent: true });
      }
    }, 30000);

    function handleVisibilityChange() {
      if (document.visibilityState === "visible") {
        loadOrder({ silent: true });
      }
    }
    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      window.clearInterval(timerId);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [detail?.order?.status, loadOrder]);

  async function handleConfirmCancel() {
    setCancelling(true);
    try {
      const updated = await cancelMyOrder(orderNumber, "Cancelled by customer");
      setDetail(updated);
      setConfirmCancel(false);
      showToast("Order cancelled and stock restored.", "info");
    } catch (err) {
      showToast(getApiErrorMessage(err, "Could not cancel order."), "error");
    } finally {
      setCancelling(false);
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl">
        <ListSkeleton rows={4} />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <ErrorState message={error || "Order not found."} onRetry={() => loadOrder()} />
        <div className="text-center">
          <Link to="/orders" className="text-sm font-medium text-indigo-600 hover:underline">
            Back to My Orders
          </Link>
        </div>
      </div>
    );
  }

  const { order, items, history } = detail;
  const canCancel = USER_CANCELLABLE_STATUSES.has(order.status);
  const isActive = ACTIVE_ORDER_STATUSES.has(order.status);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/orders" className="text-sm font-medium text-indigo-600 hover:underline">
            ← Back to My Orders
          </Link>
          <h1 className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {order.order_number}
          </h1>
          <p className="text-xs text-slate-500">
            Placed on {formatDateTime(order.created_at)}
            {isActive && " • Auto-refreshes every 30s while open"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <OrderStatusBadge status={order.status} />
          <PaymentStatusBadge status={order.payment_status} />
          {canCancel && (
            <button
              type="button"
              onClick={() => setConfirmCancel(true)}
              className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-1.5 text-sm font-semibold text-rose-700 hover:bg-rose-100"
            >
              Cancel Order
            </button>
          )}
        </div>
      </div>

      {(order.courier_name || order.tracking_number) && (
        <section className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 text-sm">
          <h2 className="font-semibold text-slate-900">Shipment Tracking</h2>
          <div className="mt-2 flex flex-wrap gap-6">
            <div>
              <span className="text-slate-600">Courier: </span>
              <span className="font-semibold text-slate-900">
                {order.courier_name || "—"}
              </span>
            </div>
            <div>
              <span className="text-slate-600">Tracking Number: </span>
              <span className="font-mono font-semibold text-slate-900">
                {order.tracking_number || "—"}
              </span>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-4 text-base font-semibold text-slate-900">
          Order Tracking Timeline
        </h2>
        <OrderTimeline currentStatus={order.status} history={history} />
      </section>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">
            Shipping Address Snapshot
          </h2>
          <div className="mt-3 space-y-1 text-sm text-slate-700">
            <p className="font-semibold text-slate-900">
              {order.shipping_address.full_name}
            </p>
            <p>{order.shipping_address.phone}</p>
            <p>
              {order.shipping_address.line1}
              {order.shipping_address.line2
                ? `, ${order.shipping_address.line2}`
                : ""}
            </p>
            <p>
              {order.shipping_address.city}, {order.shipping_address.state} —{" "}
              {order.shipping_address.postal_code}
            </p>
            <p className="text-slate-500">{order.shipping_address.country}</p>
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Payment Summary</h2>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex justify-between text-slate-600">
              <dt>Payment Method</dt>
              <dd className="uppercase font-medium text-slate-900">
                {order.payment_method}
              </dd>
            </div>
            <div className="flex justify-between text-slate-600">
              <dt>Subtotal</dt>
              <dd className="font-medium text-slate-900">
                {formatPaise(order.subtotal_paise)}
              </dd>
            </div>
            <div className="flex justify-between text-slate-600">
              <dt>Shipping</dt>
              <dd className="font-medium text-slate-900">
                {order.shipping_paise === 0
                  ? "Free"
                  : formatPaise(order.shipping_paise)}
              </dd>
            </div>
            <div className="flex justify-between border-t border-slate-200 pt-2 text-base font-bold text-slate-900">
              <dt>Total</dt>
              <dd>{formatPaise(order.total_paise)}</dd>
            </div>
          </dl>
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">
          Items ({items.length})
        </h2>
        <ul className="mt-3 divide-y divide-slate-100 text-sm">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-2 py-3"
            >
              <div>
                <p className="font-medium text-slate-900">{item.product_name}</p>
                <p className="text-xs text-slate-500">
                  SKU: {item.product_sku} • {item.quantity} ×{" "}
                  {formatPaise(item.unit_price_paise)}
                </p>
              </div>
              <span className="font-semibold text-slate-900">
                {formatPaise(item.line_total_paise)}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <ConfirmModal
        open={confirmCancel}
        title="Cancel Order"
        message={`Cancel order ${order.order_number}? Reserved stock will be restored immediately.`}
        confirmLabel="Yes, Cancel Order"
        busy={cancelling}
        onConfirm={handleConfirmCancel}
        onCancel={() => setConfirmCancel(false)}
      />
    </div>
  );
}
