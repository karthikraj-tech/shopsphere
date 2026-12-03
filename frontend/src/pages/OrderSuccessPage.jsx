import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { getApiErrorMessage } from "../api/client";
import { fetchMyOrderDetail } from "../api/orders";
import { ErrorState, ListSkeleton } from "../components/StatusStates";
import { formatPaise } from "../utils/currency";

export default function OrderSuccessPage() {
  const { orderNumber } = useParams();
  const location = useLocation();
  const [detail, setDetail] = useState(location.state?.orderDetail || null);
  const [loading, setLoading] = useState(!location.state?.orderDetail);
  const [error, setError] = useState("");

  useEffect(() => {
    if (detail) return;
    let active = true;
    fetchMyOrderDetail(orderNumber)
      .then((res) => {
        if (active) setDetail(res);
      })
      .catch((err) => {
        if (active) setError(getApiErrorMessage(err, "Order not found."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [detail, orderNumber]);

  if (loading) return <ListSkeleton rows={2} />;
  if (error || !detail) return <ErrorState message={error || "Order not found."} />;

  const { order } = detail;

  return (
    <div className="mx-auto max-w-xl rounded-2xl border border-emerald-200 bg-white p-6 text-center shadow-sm sm:p-8">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
        ✓
      </div>
      <h1 className="mt-4 text-2xl font-bold text-slate-900">
        Order Placed Successfully!
      </h1>
      <p className="mt-2 text-sm text-slate-600">
        Thank you for shopping with ShopSphere. Your order{" "}
        <span className="font-mono font-semibold text-slate-900">
          {order.order_number}
        </span>{" "}
        has been confirmed as Cash on Delivery.
      </p>

      <div className="mt-6 rounded-xl bg-slate-50 p-4 text-left text-sm">
        <div className="flex justify-between">
          <span className="text-slate-600">Total Payable (COD)</span>
          <span className="font-bold text-slate-900">
            {formatPaise(order.total_paise)}
          </span>
        </div>
        <div className="mt-2 text-slate-600">
          Shipping to:{" "}
          <span className="font-medium text-slate-900">
            {order.shipping_address.full_name}, {order.shipping_address.city}
          </span>
        </div>
      </div>

      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link
          to={`/orders/${order.order_number}`}
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Track Order
        </Link>
        <Link
          to="/products"
          className="rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          Continue Shopping
        </Link>
      </div>
    </div>
  );
}
