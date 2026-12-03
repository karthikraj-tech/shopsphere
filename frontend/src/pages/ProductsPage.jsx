import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { fetchPublicCategories, fetchPublicProducts } from "../api/catalog";
import { getApiErrorMessage } from "../api/client";
import Pagination from "../components/Pagination";
import ProductCard from "../components/ProductCard";
import {
  EmptyState,
  ErrorState,
  ProductGridSkeleton,
} from "../components/StatusStates";
import { paiseToRupeesInput, rupeesInputToPaise } from "../utils/currency";

const SORT_OPTIONS = [
  { value: "newest", label: "Newest" },
  { value: "price_asc", label: "Price: Low to High" },
  { value: "price_desc", label: "Price: High to Low" },
  { value: "name_asc", label: "Name: A to Z" },
  { value: "name_desc", label: "Name: Z to A" },
];

export default function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const q = searchParams.get("q") || "";
  const category = searchParams.get("category") || "";
  const minPriceParam = searchParams.get("min_price") || "";
  const maxPriceParam = searchParams.get("max_price") || "";
  const inStockParam = searchParams.get("in_stock") || "";
  const sort = searchParams.get("sort") || "newest";
  const page = Math.max(1, Number.parseInt(searchParams.get("page") || "1", 10) || 1);

  const [categories, setCategories] = useState([]);
  const [data, setData] = useState({ items: [], page: 1, total: 0, total_pages: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Local controlled form inputs synced from URL
  const [draftQ, setDraftQ] = useState(q);
  const [draftCategory, setDraftCategory] = useState(category);
  const [draftMinRupees, setDraftMinRupees] = useState(paiseToRupeesInput(minPriceParam));
  const [draftMaxRupees, setDraftMaxRupees] = useState(paiseToRupeesInput(maxPriceParam));
  const [draftInStock, setDraftInStock] = useState(inStockParam === "true");

  useEffect(() => {
    setDraftQ(q);
    setDraftCategory(category);
    setDraftMinRupees(paiseToRupeesInput(minPriceParam));
    setDraftMaxRupees(paiseToRupeesInput(maxPriceParam));
    setDraftInStock(inStockParam === "true");
  }, [q, category, minPriceParam, maxPriceParam, inStockParam]);

  useEffect(() => {
    fetchPublicCategories()
      .then((cats) => setCategories(cats || []))
      .catch(() => setCategories([]));
  }, []);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, per_page: 12, sort };
      if (q) params.q = q;
      if (category) params.category = category;
      if (minPriceParam) params.min_price = minPriceParam;
      if (maxPriceParam) params.max_price = maxPriceParam;
      if (inStockParam) params.in_stock = inStockParam;

      const res = await fetchPublicProducts(params);
      setData(res);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load products."));
    } finally {
      setLoading(false);
    }
  }, [q, category, minPriceParam, maxPriceParam, inStockParam, sort, page]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  function applyFiltersToUrl(overrides = {}) {
    const next = new URLSearchParams();
    const nextQ = overrides.q !== undefined ? overrides.q : draftQ.trim();
    const nextCat = overrides.category !== undefined ? overrides.category : draftCategory;
    const nextMin =
      overrides.min_price !== undefined
        ? overrides.min_price
        : rupeesInputToPaise(draftMinRupees);
    const nextMax =
      overrides.max_price !== undefined
        ? overrides.max_price
        : rupeesInputToPaise(draftMaxRupees);
    const nextStock =
      overrides.in_stock !== undefined ? overrides.in_stock : draftInStock;
    const nextSort = overrides.sort !== undefined ? overrides.sort : sort;
    const nextPage = overrides.page !== undefined ? overrides.page : 1;

    if (nextQ) next.set("q", nextQ);
    if (nextCat) next.set("category", nextCat);
    if (nextMin !== null && nextMin !== "") next.set("min_price", String(nextMin));
    if (nextMax !== null && nextMax !== "") next.set("max_price", String(nextMax));
    if (nextStock) next.set("in_stock", "true");
    if (nextSort && nextSort !== "newest") next.set("sort", nextSort);
    if (nextPage > 1) next.set("page", String(nextPage));

    setSearchParams(next);
    setDrawerOpen(false);
  }

  function clearFilters() {
    setSearchParams(new URLSearchParams());
    setDrawerOpen(false);
  }

  const filterForm = (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        applyFiltersToUrl({ page: 1 });
      }}
      className="space-y-5"
    >
      <div>
        <label htmlFor="filter-q" className="block text-sm font-medium text-slate-700">
          Search
        </label>
        <input
          id="filter-q"
          type="search"
          placeholder="Name, SKU, keyword..."
          value={draftQ}
          onChange={(e) => setDraftQ(e.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
      </div>

      <div>
        <label
          htmlFor="filter-category"
          className="block text-sm font-medium text-slate-700"
        >
          Category
        </label>
        <select
          id="filter-category"
          value={draftCategory}
          onChange={(e) => setDraftCategory(e.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All categories</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.slug}>
              {cat.name}
            </option>
          ))}
        </select>
      </div>

      <div>
        <span className="block text-sm font-medium text-slate-700">Price Range (₹)</span>
        <div className="mt-1 grid grid-cols-2 gap-2">
          <input
            type="number"
            min="0"
            step="1"
            placeholder="Min ₹"
            aria-label="Minimum price in rupees"
            value={draftMinRupees}
            onChange={(e) => setDraftMinRupees(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="number"
            min="0"
            step="1"
            placeholder="Max ₹"
            aria-label="Maximum price in rupees"
            value={draftMaxRupees}
            onChange={(e) => setDraftMaxRupees(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          checked={draftInStock}
          onChange={(e) => setDraftInStock(e.target.checked)}
          className="h-4 w-4 rounded border-slate-300 text-indigo-600"
        />
        <span>In stock only</span>
      </label>

      <div className="flex flex-col gap-2 pt-1">
        <button
          type="submit"
          className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Apply Filters
        </button>
        <button
          type="button"
          onClick={clearFilters}
          className="w-full rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Reset
        </button>
      </div>
    </form>
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Catalog</h1>
          <p className="text-sm text-slate-600">
            {loading ? "Loading products..." : `${data.total} product(s) found`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 lg:hidden"
          >
            Filters
          </button>

          <label htmlFor="catalog-sort" className="sr-only">
            Sort products
          </label>
          <select
            id="catalog-sort"
            value={sort}
            onChange={(e) => applyFiltersToUrl({ sort: e.target.value, page: 1 })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            {SORT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
        <aside className="hidden rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:block lg:self-start">
          <h2 className="mb-4 text-base font-semibold text-slate-900">Filters</h2>
          {filterForm}
        </aside>

        <div className="lg:col-span-3">
          {loading ? (
            <ProductGridSkeleton count={6} />
          ) : error ? (
            <ErrorState message={error} onRetry={loadProducts} />
          ) : data.items.length === 0 ? (
            <EmptyState
              title="No matching products"
              description="Try clearing or widening your search and price filters."
              actionLabel="Clear All Filters"
              onAction={clearFilters}
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {data.items.map((product) => (
                  <ProductCard key={product.id} product={product} />
                ))}
              </div>
              <Pagination
                page={data.page}
                totalPages={data.total_pages}
                onPageChange={(nextPage) => applyFiltersToUrl({ page: nextPage })}
              />
            </>
          )}
        </div>
      </div>

      {drawerOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Product filters"
        >
          <div
            className="fixed inset-0 bg-slate-900/50"
            onClick={() => setDrawerOpen(false)}
          />
          <div className="relative z-10 flex h-full w-full max-w-xs flex-col overflow-y-auto bg-white p-5 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">Filters</h2>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-sm text-slate-600"
              >
                Close
              </button>
            </div>
            {filterForm}
          </div>
        </div>
      )}
    </div>
  );
}
