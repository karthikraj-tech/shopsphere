import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchPublicProduct } from "../api/catalog";
import { getApiErrorMessage } from "../api/client";
import ProductImage from "../components/ProductImage";
import { ErrorState } from "../components/StatusStates";
import { useCart } from "../context/CartContext";
import { formatPaise } from "../utils/currency";

export default function ProductDetailPage() {
  const { slug } = useParams();
  const { addItem } = useCart();

  const [product, setProduct] = useState(null);
  const [quantity, setQuantity] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);

  const loadProduct = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchPublicProduct(slug);
      setProduct(data);
      setQuantity(1);
    } catch (err) {
      setError(getApiErrorMessage(err, "Product not found."));
    } finally {
      setLoading(false);
    }
  }, [slug]);

  useEffect(() => {
    loadProduct();
  }, [loadProduct]);

  if (loading) {
    return (
      <div className="grid animate-pulse grid-cols-1 gap-8 rounded-xl border border-slate-200 bg-white p-6 md:grid-cols-2">
        <div className="aspect-[4/3] rounded-xl bg-slate-200" />
        <div className="space-y-4">
          <div className="h-4 w-28 rounded bg-slate-200" />
          <div className="h-8 w-3/4 rounded bg-slate-200" />
          <div className="h-6 w-32 rounded bg-slate-200" />
          <div className="h-20 w-full rounded bg-slate-200" />
        </div>
      </div>
    );
  }

  if (error || !product) {
    return (
      <div className="space-y-4">
        <ErrorState message={error || "Product not found."} onRetry={loadProduct} />
        <div className="text-center">
          <Link to="/products" className="text-sm font-medium text-indigo-600 hover:underline">
            Back to Catalog
          </Link>
        </div>
      </div>
    );
  }

  const maxAllowed = Math.min(product.stock, 10);
  const outOfStock = product.stock <= 0;

  async function handleAdd() {
    setAdding(true);
    try {
      await addItem(product, quantity);
    } finally {
      setAdding(false);
    }
  }

  return (
    <div className="space-y-6">
      <nav className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
        <Link to="/products" className="hover:text-indigo-600">
          Catalog
        </Link>
        <span>/</span>
        {product.category && (
          <>
            <Link
              to={`/products?category=${encodeURIComponent(product.category.slug)}`}
              className="hover:text-indigo-600"
            >
              {product.category.name}
            </Link>
            <span>/</span>
          </>
        )}
        <span className="font-medium text-slate-900">{product.name}</span>
      </nav>

      <div className="grid grid-cols-1 gap-8 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-2 md:p-8">
        <div className="aspect-[4/3] overflow-hidden rounded-xl bg-slate-100">
          <ProductImage
            src={product.image_url}
            alt={product.name}
            className="h-full w-full object-cover"
          />
        </div>

        <div className="flex flex-col space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-medium uppercase tracking-wide text-indigo-600">
              {product.category?.name || "Product"}
            </span>
            <span className="font-mono text-xs text-slate-500">SKU: {product.sku}</span>
          </div>

          <h1 className="text-2xl font-bold text-slate-900 sm:text-3xl">
            {product.name}
          </h1>

          <div className="flex flex-wrap items-center gap-3">
            <span className="text-2xl font-bold text-slate-900">
              {formatPaise(product.price_paise)}
            </span>
            {outOfStock ? (
              <span className="rounded-full bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-700">
                Out of stock
              </span>
            ) : product.stock <= 5 ? (
              <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
                Only {product.stock} left in stock
              </span>
            ) : (
              <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                In stock ({product.stock} available)
              </span>
            )}
          </div>

          <p className="text-sm leading-relaxed text-slate-700">
            {product.description || "No description provided."}
          </p>

          <div className="mt-auto space-y-4 border-t border-slate-100 pt-5">
            {!outOfStock && (
              <div className="flex items-center gap-3">
                <label
                  htmlFor="detail-qty"
                  className="text-sm font-medium text-slate-700"
                >
                  Quantity
                </label>
                <select
                  id="detail-qty"
                  value={quantity}
                  onChange={(e) => setQuantity(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {Array.from({ length: Math.max(1, maxAllowed) }).map((_, i) => (
                    <option key={i + 1} value={i + 1}>
                      {i + 1}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                disabled={outOfStock || adding}
                onClick={handleAdd}
                className="flex-1 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
              >
                {outOfStock
                  ? "Out of Stock"
                  : adding
                  ? "Adding..."
                  : "Add to Cart"}
              </button>
              <Link
                to="/cart"
                className="rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                View Cart
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
