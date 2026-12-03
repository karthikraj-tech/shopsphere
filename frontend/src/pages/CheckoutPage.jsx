import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { createAddress, fetchAddresses } from "../api/addresses";
import { getApiErrorMessage } from "../api/client";
import { checkoutOrder } from "../api/orders";
import { EmptyState, ErrorState, ListSkeleton } from "../components/StatusStates";
import { useCart } from "../context/CartContext";
import { useToast } from "../context/ToastContext";
import { formatPaise } from "../utils/currency";

function createIdempotencyKey() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `ord-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

const EMPTY_ADDR = {
  full_name: "",
  phone: "",
  line1: "",
  line2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "India",
  is_default: true,
};

export default function CheckoutPage() {
  const { cart, loading: cartLoading, refreshCart, clearAfterCheckout } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [addresses, setAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState(null);
  const [addrLoading, setAddrLoading] = useState(true);
  const [addrError, setAddrError] = useState("");
  const [showNewAddress, setShowNewAddress] = useState(false);
  const [newAddress, setNewAddress] = useState(EMPTY_ADDR);
  const [savingAddr, setSavingAddr] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [checkoutError, setCheckoutError] = useState("");
  const [priceChanged, setPriceChanged] = useState(false);

  // One idempotency key per checkout attempt; reused on retries.
  const idempotencyKeyRef = useRef(createIdempotencyKey());

  const loadAddresses = useCallback(async () => {
    setAddrLoading(true);
    setAddrError("");
    try {
      const list = await fetchAddresses();
      setAddresses(list);
      if (list.length > 0) {
        const def = list.find((a) => a.is_default) || list[0];
        setSelectedAddressId((prev) =>
          prev && list.some((a) => a.id === prev) ? prev : def.id
        );
      } else {
        setShowNewAddress(true);
      }
    } catch (err) {
      setAddrError(getApiErrorMessage(err, "Could not load addresses."));
    } finally {
      setAddrLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAddresses();
  }, [loadAddresses]);

  function handleSelectAddress(id) {
    if (id !== selectedAddressId) {
      setSelectedAddressId(id);
      idempotencyKeyRef.current = createIdempotencyKey();
      setCheckoutError("");
    }
  }

  async function handleSaveAddress(e) {
    e.preventDefault();
    setSavingAddr(true);
    try {
      const created = await createAddress(newAddress);
      setAddresses((prev) => [created, ...prev]);
      setSelectedAddressId(created.id);
      idempotencyKeyRef.current = createIdempotencyKey();
      setNewAddress(EMPTY_ADDR);
      setShowNewAddress(false);
      showToast("Address saved.", "success");
    } catch (err) {
      showToast(getApiErrorMessage(err, "Could not save address."), "error");
    } finally {
      setSavingAddr(false);
    }
  }

  async function handlePlaceOrder() {
    if (!selectedAddressId || submitting) return;
    setSubmitting(true);
    setCheckoutError("");
    setPriceChanged(false);

    const expectedItemPrices = {};
    for (const item of cart.items) {
      expectedItemPrices[item.product_id] = item.unit_price_paise;
    }

    try {
      const result = await checkoutOrder({
        addressId: selectedAddressId,
        paymentMethod: "cod",
        idempotencyKey: idempotencyKeyRef.current,
        expectedSubtotalPaise: cart.subtotal_paise,
        expectedTotalPaise: cart.estimated_total_paise,
        expectedItemPrices,
      });
      clearAfterCheckout();
      showToast("Order placed successfully!", "success");
      navigate(`/orders/${result.order.order_number}/success`, {
        replace: true,
        state: { orderDetail: result },
      });
    } catch (err) {
      const msg = getApiErrorMessage(err, "Could not place order. You can safely retry.");
      setCheckoutError(msg);
      if (err?.response?.status === 409 && msg.toLowerCase().includes("price")) {
        setPriceChanged(true);
      }
      showToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRefreshReview() {
    await refreshCart();
    idempotencyKeyRef.current = createIdempotencyKey();
    setCheckoutError("");
    setPriceChanged(false);
  }

  if (cartLoading || addrLoading) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-slate-900">Checkout Review</h1>
        <ListSkeleton rows={4} />
      </div>
    );
  }

  if (!cart.items || cart.items.length === 0) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-slate-900">Checkout Review</h1>
        <EmptyState
          title="Your cart is empty"
          description="Add products to your cart before checking out."
          actionLabel="Go to Catalog"
          actionTo="/products"
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold text-slate-900">Checkout Review</h1>
        <Link to="/cart" className="text-sm font-medium text-indigo-600 hover:underline">
          Edit Cart
        </Link>
      </div>

      {checkoutError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          <span>{checkoutError}</span>
          {priceChanged && (
            <button
              type="button"
              onClick={handleRefreshReview}
              className="rounded-lg bg-rose-700 px-3 py-1.5 font-medium text-white hover:bg-rose-800"
            >
              Refresh Prices & Review
            </button>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-slate-900">
                1. Shipping Address
              </h2>
              <button
                type="button"
                onClick={() => setShowNewAddress((prev) => !prev)}
                className="text-sm font-medium text-indigo-600 hover:underline"
              >
                {showNewAddress ? "Cancel New Address" : "+ Add New Address"}
              </button>
            </div>

            {addrError && <ErrorState message={addrError} onRetry={loadAddresses} />}

            {addresses.length > 0 && (
              <div className="mt-4 space-y-3">
                {addresses.map((addr) => (
                  <label
                    key={addr.id}
                    className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 text-sm ${
                      selectedAddressId === addr.id
                        ? "border-indigo-600 bg-indigo-50/40"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <input
                      type="radio"
                      name="shipping_address"
                      checked={selectedAddressId === addr.id}
                      onChange={() => handleSelectAddress(addr.id)}
                      className="mt-1 h-4 w-4 text-indigo-600"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-slate-900">
                          {addr.full_name}
                        </span>
                        <span className="text-slate-600">{addr.phone}</span>
                        {addr.is_default && (
                          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                            Default
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-slate-600">
                        {addr.line1}
                        {addr.line2 ? `, ${addr.line2}` : ""}, {addr.city},{" "}
                        {addr.state} — {addr.postal_code} ({addr.country})
                      </p>
                    </div>
                  </label>
                ))}
              </div>
            )}

            {showNewAddress && (
              <form
                onSubmit={handleSaveAddress}
                className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-200 pt-4 sm:grid-cols-2"
              >
                <input
                  required
                  placeholder="Full Name"
                  value={newAddress.full_name}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, full_name: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  placeholder="Phone Number"
                  value={newAddress.phone}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, phone: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  placeholder="Address Line 1"
                  value={newAddress.line1}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, line1: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
                />
                <input
                  placeholder="Address Line 2 (optional)"
                  value={newAddress.line2}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, line2: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
                />
                <input
                  required
                  placeholder="City"
                  value={newAddress.city}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, city: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  placeholder="State"
                  value={newAddress.state}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, state: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  placeholder="Postal Code"
                  value={newAddress.postal_code}
                  onChange={(e) =>
                    setNewAddress({ ...newAddress, postal_code: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  disabled={savingAddr}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {savingAddr ? "Saving..." : "Save Address"}
                </button>
              </form>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">
              2. Payment Method
            </h2>
            <div className="mt-3 rounded-lg border border-indigo-600 bg-indigo-50/40 p-3.5 text-sm">
              <div className="font-semibold text-slate-900">Cash on Delivery (COD)</div>
              <p className="mt-0.5 text-slate-600">
                Pay in cash or UPI upon delivery.
              </p>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">
              3. Review Items ({cart.item_count})
            </h2>
            <ul className="mt-3 divide-y divide-slate-100 text-sm">
              {cart.items.map((item) => (
                <li
                  key={item.product_id}
                  className="flex items-center justify-between gap-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-900">
                      {item.product.name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {item.quantity} × {formatPaise(item.unit_price_paise)}
                    </p>
                  </div>
                  <span className="font-semibold text-slate-900">
                    {formatPaise(item.line_total_paise)}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:self-start">
          <h2 className="text-base font-semibold text-slate-900">Order Total</h2>
          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between text-slate-600">
              <dt>Subtotal</dt>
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
              <dt>Total Payable</dt>
              <dd>{formatPaise(cart.estimated_total_paise)}</dd>
            </div>
          </dl>

          <button
            type="button"
            disabled={submitting || !selectedAddressId}
            onClick={handlePlaceOrder}
            className="mt-5 w-full rounded-lg bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
          >
            {submitting ? "Placing Order..." : "Place Order (COD)"}
          </button>
          <p className="mt-2 text-center text-xs text-slate-500">
            Protected against duplicate submissions.
          </p>
        </aside>
      </div>
    </div>
  );
}
