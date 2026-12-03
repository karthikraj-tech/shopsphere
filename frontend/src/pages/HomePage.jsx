import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchPublicCategories, fetchPublicProducts } from "../api/catalog";
import { getApiErrorMessage } from "../api/client";
import ProductCard from "../components/ProductCard";
import {
  EmptyState,
  ErrorState,
  ProductGridSkeleton,
} from "../components/StatusStates";

export default function HomePage() {
  const [categories, setCategories] = useState([]);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadHome = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [cats, prods] = await Promise.all([
        fetchPublicCategories(),
        fetchPublicProducts({ sort: "newest", per_page: 8 }),
      ]);
      setCategories(cats || []);
      setProducts(prods.items || []);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load storefront."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHome();
  }, [loadHome]);

  return (
    <div className="space-y-10">
      <section className="rounded-2xl bg-indigo-600 px-6 py-10 text-white shadow-sm sm:px-10 sm:py-12">
        <div className="max-w-2xl space-y-4">
          <span className="inline-block rounded-full bg-indigo-500/60 px-3 py-1 text-xs font-semibold uppercase tracking-wide">
            Free shipping on orders ₹499+
          </span>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Everyday essentials, delivered reliably.
          </h1>
          <p className="text-sm text-indigo-100 sm:text-base">
            Browse electronics, home gear, books, and fitness essentials with live
            stock availability and step-by-step order tracking.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to="/products"
              className="rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-indigo-700 hover:bg-indigo-50"
            >
              Shop Catalog
            </Link>
            <Link
              to="/orders"
              className="rounded-lg border border-indigo-300/60 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500"
            >
              Track Orders
            </Link>
          </div>
        </div>
      </section>

      {categories.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900">
              Shop by Category
            </h2>
            <Link
              to="/products"
              className="text-sm font-medium text-indigo-600 hover:underline"
            >
              View all
            </Link>
          </div>
          <div className="flex flex-wrap gap-2">
            {categories.map((cat) => (
              <Link
                key={cat.id}
                to={`/products?category=${encodeURIComponent(cat.slug)}`}
                className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-indigo-300 hover:text-indigo-600"
              >
                {cat.name}
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900">
            Latest Products
          </h2>
          <Link
            to="/products"
            className="text-sm font-medium text-indigo-600 hover:underline"
          >
            Browse full catalog
          </Link>
        </div>

        {loading ? (
          <ProductGridSkeleton count={8} />
        ) : error ? (
          <ErrorState message={error} onRetry={loadHome} />
        ) : products.length === 0 ? (
          <EmptyState
            title="No products available yet"
            description="Check back soon or ask an administrator to seed demo products."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {products.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
