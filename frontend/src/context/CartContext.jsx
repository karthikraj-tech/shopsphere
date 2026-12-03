import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  addCartItem,
  fetchCart,
  mergeCart,
  removeCartItem,
  updateCartItem,
} from "../api/cart";
import { fetchPublicProducts } from "../api/catalog";
import { getApiErrorMessage } from "../api/client";
import { useAuth } from "./AuthContext";
import { useToast } from "./ToastContext";

const GUEST_CART_KEY = "shopsphere_guest_cart_v1";
const SHIPPING_FEE_PAISE = 4900;
const FREE_SHIPPING_THRESHOLD_PAISE = 49900;
const MAX_CART_ITEM_QTY = 10;

const EMPTY_CART = {
  items: [],
  subtotal_paise: 0,
  shipping_paise: 0,
  free_shipping_threshold_paise: FREE_SHIPPING_THRESHOLD_PAISE,
  estimated_total_paise: 0,
  item_count: 0,
  max_item_qty: MAX_CART_ITEM_QTY,
};

function createMergeKey() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `merge-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function readGuestCart() {
  try {
    const raw = localStorage.getItem(GUEST_CART_KEY);
    if (!raw) return { mergeKey: createMergeKey(), items: [] };
    const parsed = JSON.parse(raw);
    const items = Array.isArray(parsed?.items)
      ? parsed.items
          .filter(
            (i) =>
              Number.isInteger(i?.product_id) &&
              i.product_id > 0 &&
              Number.isInteger(i?.quantity) &&
              i.quantity > 0
          )
          .map((i) => ({ product_id: i.product_id, quantity: i.quantity }))
      : [];
    return {
      mergeKey:
        typeof parsed?.mergeKey === "string" && parsed.mergeKey
          ? parsed.mergeKey
          : createMergeKey(),
      items,
    };
  } catch {
    return { mergeKey: createMergeKey(), items: [] };
  }
}

function writeGuestCart(data) {
  try {
    if (!data.items.length) {
      localStorage.removeItem(GUEST_CART_KEY);
      return;
    }
    localStorage.setItem(
      GUEST_CART_KEY,
      JSON.stringify({
        mergeKey: data.mergeKey || createMergeKey(),
        items: data.items.map((i) => ({
          product_id: i.product_id,
          quantity: i.quantity,
        })),
      })
    );
  } catch {
    // Ignore storage quota errors
  }
}

function clearGuestCart() {
  try {
    localStorage.removeItem(GUEST_CART_KEY);
  } catch {
    // Ignore
  }
}

const CartContext = createContext(null);

export function CartProvider({ children }) {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const { showToast } = useToast();
  const [cart, setCart] = useState(EMPTY_CART);
  const [loading, setLoading] = useState(true);
  const mergeInFlightRef = useRef(false);

  const hydrateGuestCart = useCallback(async () => {
    const guest = readGuestCart();
    if (guest.items.length === 0) {
      setCart(EMPTY_CART);
      setLoading(false);
      return;
    }

    setLoading(true);
    try {
      const catalogRes = await fetchPublicProducts({ per_page: 50 });
      const byId = new Map(
        (catalogRes.items || []).map((product) => [product.id, product])
      );

      let subtotal = 0;
      let count = 0;
      const hydratedItems = [];

      for (const entry of guest.items) {
        const product = byId.get(entry.product_id);
        if (!product) {
          hydratedItems.push({
            id: entry.product_id,
            product_id: entry.product_id,
            quantity: entry.quantity,
            unit_price_paise: 0,
            line_total_paise: 0,
            available: false,
            stock_issue: "Product is no longer available.",
            product: {
              id: entry.product_id,
              name: `Unavailable Product #${entry.product_id}`,
              slug: "",
              sku: "—",
              price_paise: 0,
              stock: 0,
              image_url: null,
              is_active: false,
            },
          });
          count += entry.quantity;
          continue;
        }

        const lineTotal = product.price_paise * entry.quantity;
        subtotal += lineTotal;
        count += entry.quantity;
        hydratedItems.push({
          id: entry.product_id,
          product_id: entry.product_id,
          quantity: entry.quantity,
          unit_price_paise: product.price_paise,
          line_total_paise: lineTotal,
          available: product.is_active && entry.quantity <= product.stock,
          stock_issue:
            entry.quantity > product.stock
              ? `Only ${product.stock} left in stock.`
              : null,
          product,
        });
      }

      const shipping =
        subtotal <= 0 || subtotal >= FREE_SHIPPING_THRESHOLD_PAISE
          ? 0
          : SHIPPING_FEE_PAISE;

      setCart({
        items: hydratedItems,
        subtotal_paise: subtotal,
        shipping_paise: shipping,
        free_shipping_threshold_paise: FREE_SHIPPING_THRESHOLD_PAISE,
        estimated_total_paise: subtotal + shipping,
        item_count: count,
        max_item_qty: MAX_CART_ITEM_QTY,
      });
    } catch {
      setCart(EMPTY_CART);
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshCart = useCallback(async () => {
    if (authLoading) return;
    if (!isAuthenticated) {
      await hydrateGuestCart();
      return;
    }

    setLoading(true);
    try {
      const guest = readGuestCart();
      if (guest.items.length > 0 && !mergeInFlightRef.current) {
        mergeInFlightRef.current = true;
        try {
          const result = await mergeCart(guest.mergeKey, guest.items);
          clearGuestCart();
          setCart(result.cart);
          if (Array.isArray(result.warnings) && result.warnings.length > 0) {
            showToast(result.warnings[0], "info");
          }
          return;
        } finally {
          mergeInFlightRef.current = false;
        }
      }

      const serverCart = await fetchCart();
      setCart(serverCart);
    } catch {
      setCart(EMPTY_CART);
    } finally {
      setLoading(false);
    }
  }, [authLoading, hydrateGuestCart, isAuthenticated, showToast]);

  useEffect(() => {
    refreshCart();
  }, [refreshCart]);

  const addItem = useCallback(
    async (product, quantity = 1) => {
      if (isAuthenticated) {
        try {
          const updated = await addCartItem(product.id, quantity);
          setCart(updated);
          showToast(`Added ${product.name} to cart.`, "success");
          return true;
        } catch (err) {
          showToast(getApiErrorMessage(err, "Could not add item to cart."), "error");
          return false;
        }
      }

      const guest = readGuestCart();
      const existing = guest.items.find((i) => i.product_id === product.id);
      const nextQty = (existing ? existing.quantity : 0) + quantity;
      if (nextQty > MAX_CART_ITEM_QTY) {
        showToast(`Maximum ${MAX_CART_ITEM_QTY} units allowed per item.`, "error");
        return false;
      }
      if (nextQty > product.stock) {
        showToast(
          `Only ${product.stock} unit(s) available for ${product.name}.`,
          "error"
        );
        return false;
      }

      const nextItems = existing
        ? guest.items.map((i) =>
            i.product_id === product.id ? { ...i, quantity: nextQty } : i
          )
        : [...guest.items, { product_id: product.id, quantity: nextQty }];

      writeGuestCart({ mergeKey: guest.mergeKey, items: nextItems });
      await hydrateGuestCart();
      showToast(`Added ${product.name} to cart.`, "success");
      return true;
    },
    [hydrateGuestCart, isAuthenticated, showToast]
  );

  const updateQuantity = useCallback(
    async (productId, quantity) => {
      if (isAuthenticated) {
        try {
          const updated = await updateCartItem(productId, quantity);
          setCart(updated);
          return true;
        } catch (err) {
          showToast(getApiErrorMessage(err, "Could not update quantity."), "error");
          return false;
        }
      }

      const guest = readGuestCart();
      const nextItems =
        quantity <= 0
          ? guest.items.filter((i) => i.product_id !== productId)
          : guest.items.map((i) =>
              i.product_id === productId
                ? { ...i, quantity: Math.min(quantity, MAX_CART_ITEM_QTY) }
                : i
            );
      writeGuestCart({ mergeKey: guest.mergeKey, items: nextItems });
      await hydrateGuestCart();
      return true;
    },
    [hydrateGuestCart, isAuthenticated, showToast]
  );

  const removeItem = useCallback(
    async (productId) => {
      if (isAuthenticated) {
        try {
          const updated = await removeCartItem(productId);
          setCart(updated);
          showToast("Item removed from cart.", "info");
          return true;
        } catch (err) {
          showToast(getApiErrorMessage(err, "Could not remove item."), "error");
          return false;
        }
      }

      const guest = readGuestCart();
      const nextItems = guest.items.filter((i) => i.product_id !== productId);
      writeGuestCart({ mergeKey: guest.mergeKey, items: nextItems });
      await hydrateGuestCart();
      showToast("Item removed from cart.", "info");
      return true;
    },
    [hydrateGuestCart, isAuthenticated, showToast]
  );

  const clearAfterCheckout = useCallback(() => {
    setCart(EMPTY_CART);
  }, []);

  return (
    <CartContext.Provider
      value={{
        cart,
        loading,
        itemCount: cart.item_count || 0,
        addItem,
        updateQuantity,
        removeItem,
        refreshCart,
        clearAfterCheckout,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) {
    throw new Error("useCart must be used within a CartProvider");
  }
  return ctx;
}
