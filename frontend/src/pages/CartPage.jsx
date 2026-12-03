import { Link, useNavigate } from "react-router-dom";
import ProductImage from "../components/ProductImage";
import { EmptyState, ListSkeleton } from "../components/StatusStates";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { formatPaise } from "../utils/currency";

export default function CartPage() {
  const { cart, loading, updateQuantity, removeItem } = useCart();
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();

  if (loading) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-slate-900">Your Cart</h1>
        <ListSkeleton rows={3} />
      </div>
    );
  }

  if (!cart.items || cart.items.length === 0) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-slate-900">Your Cart</h1>
        <EmptyState
          title="Your cart is empty"
          description="Browse the catalog and add items to get started."
          actionLabel="Browse Products"
          actionTo="/products"
        />
      </div>
    );
  }

  const hasUnavailable = cart.items.some((item) => !item.available);
  const threshold = cart.free_shipping_threshold_paise || 49900;
  const remainingForFree = Math.max(0, threshold - cart.subtotal_paise);

  function handleCheckoutClick() {
    if (!isAuthenticated) {
      navigate("/login", { state: { from: { pathname: "/checkout" } } });
      return;
    }
    navigate("/checkout");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold text-slate-900">Your Cart</h1>
        {!isAuthenticated && (
          <span className="text-xs text-slate-600">
            Guest cart saved in this browser — merges automatically when you sign in.
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {cart.items.map((item) => {
            const maxAllowed = Math.min(
              item.product.stock || 0,
              cart.max_item_qty || 10
            );
            return (
              <div
                key={item.product_id}
                className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
              >
                <Link
                  to={item.product.slug ? `/products/${item.product.slug}` : "/products"}
                  className="h-20 w-24 shrink-0 overflow-hidden rounded-lg bg-slate-100"
                >
                  <ProductImage
                    src={item.product.image_url}
                    alt={item.product.name}
                    className="h-full w-full object-cover"
                  />
                </Link>

                <div className="min-w-0 flex-1 space-y-1">
                  <Link
                    to={item.product.slug ? `/products/${item.product.slug}` : "/products"}
                    className="block truncate font-semibold text-slate-900 hover:text-indigo-600"
                  >
                    {item.product.name}
                  </Link>
                  <p className="text-sm text-slate-600">
                    {formatPaise(item.unit_price_paise)} each
                  </p>
                  {item.stock_issue && (
                    <p className="text-xs font-medium text-rose-700">
                      {item.stock_issue}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-end">
                  <div className="inline-flex items-center rounded-lg border border-slate-300">
                    <button
                      type="button"
                      aria-label={`Decrease quantity of ${item.product.name}`}
                      onClick={() => updateQuantity(item.product_id, item.quantity - 1)}
                      className="px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      −
                    </button>
                    <span className="px-3 py-1.5 text-sm font-medium text-slate-900">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      aria-label={`Increase quantity of ${item.product.name}`}
                      disabled={item.quantity >= maxAllowed}
                      onClick={() => updateQuantity(item.product_id, item.quantity + 1)}
                      className="px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      +
                    </button>
                  </div>

                  <span className="w-24 text-right font-semibold text-slate-900">
                    {formatPaise(item.line_total_paise)}
                  </span>

                  <button
                    type="button"
                    onClick={() => removeItem(item.product_id)}
                    className="text-sm font-medium text-rose-600 hover:text-rose-800"
                  >
                    Remove
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:self-start">
          <h2 className="text-base font-semibold text-slate-900">Order Summary</h2>

          <div className="mt-3 rounded-lg bg-indigo-50 px-3 py-2 text-xs text-indigo-800">
            {remainingForFree === 0
              ? "You unlocked FREE shipping!"
              : `Add ${formatPaise(remainingForFree)} more for FREE shipping.`}
          </div>

          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between text-slate-600">
              <dt>Subtotal ({cart.item_count} items)</dt>
              <dd className="font-medium text-slate-900">
                {formatPaise(cart.subtotal_paise)}
              </dd>
            </div>
            <div className="flex justify-between text-slate-600">
              <dt>Shipping</dt>
              <dd className="font-medium text-slate-900">
                {cart.shipping_paise === 0 ? "Free" : formatPaise(cart.shipping_paise)}
              </dd>
            </div>
            <div className="flex justify-between border-t border-slate-200 pt-3 text-base font-bold text-slate-900">
              <dt>Estimated Total</dt>
              <dd>{formatPaise(cart.estimated_total_paise)}</dd>
            </div>
          </dl>

          {hasUnavailable && (
            <p className="mt-3 text-xs font-medium text-rose-700">
              Fix unavailable or out-of-stock items before checking out.
            </p>
          )}

          <button
            type="button"
            disabled={hasUnavailable}
            onClick={handleCheckoutClick}
            className="mt-5 w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
          >
            {isAuthenticated ? "Proceed to Checkout" : "Login to Checkout"}
          </button>
        </aside>
      </div>
    </div>
  );
}
