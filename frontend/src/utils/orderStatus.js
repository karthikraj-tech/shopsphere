export const ORDER_STATUS_META = {
  pending_payment: {
    label: "Pending Payment",
    badge: "bg-amber-50 text-amber-800 border-amber-200",
  },
  placed: {
    label: "Placed",
    badge: "bg-indigo-50 text-indigo-800 border-indigo-200",
  },
  confirmed: {
    label: "Confirmed",
    badge: "bg-indigo-50 text-indigo-800 border-indigo-200",
  },
  packed: {
    label: "Packed",
    badge: "bg-indigo-50 text-indigo-800 border-indigo-200",
  },
  shipped: {
    label: "Shipped",
    badge: "bg-indigo-100 text-indigo-900 border-indigo-300",
  },
  delivered: {
    label: "Delivered",
    badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  cancelled: {
    label: "Cancelled",
    badge: "bg-rose-50 text-rose-800 border-rose-200",
  },
};

export const PAYMENT_STATUS_META = {
  unpaid: {
    label: "Unpaid",
    badge: "bg-slate-100 text-slate-700 border-slate-200",
  },
  paid: {
    label: "Paid",
    badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  failed: {
    label: "Failed",
    badge: "bg-rose-50 text-rose-800 border-rose-200",
  },
  refund_review: {
    label: "Refund Review",
    badge: "bg-amber-50 text-amber-800 border-amber-200",
  },
};

export const ADMIN_NEXT_STATUSES = {
  pending_payment: ["cancelled"],
  placed: ["confirmed", "cancelled"],
  confirmed: ["packed", "cancelled"],
  packed: ["shipped", "cancelled"],
  shipped: ["delivered"],
  delivered: [],
  cancelled: [],
};

export const ACTIVE_ORDER_STATUSES = new Set([
  "pending_payment",
  "placed",
  "confirmed",
  "packed",
  "shipped",
]);

export const USER_CANCELLABLE_STATUSES = new Set(["placed", "confirmed"]);

export const ORDER_TIMELINE_STEPS = [
  "placed",
  "confirmed",
  "packed",
  "shipped",
  "delivered",
];

export function formatDateTime(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}
