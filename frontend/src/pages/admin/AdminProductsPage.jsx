import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  fetchAdminCategories,
  fetchAdminProducts,
  updateAdminProduct,
} from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import ConfirmModal from "../../components/ConfirmModal";
import Pagination from "../../components/Pagination";
import ProductImage from "../../components/ProductImage";
import { EmptyState, ErrorState, ListSkeleton } from "../../components/StatusStates";
import StockAdjustModal from "../../components/StockAdjustModal";
import { useToast } from "../../context/ToastContext";
import { formatPaise } from "../../utils/currency";

export default function AdminProductsPage() {
  const { showToast } = useToast();
  const [categories, setCategories] = useState([]);
  const [data, setData] = useState({ items: [], page: 1, total: 0, total_pages: 0 });
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [isActiveFilter, setIsActiveFilter] = useState("");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [stockTarget, setStockTarget] = useState(null);
  const [toggleTarget, setToggleTarget] = useState(null);
  const [toggling, setToggling] = useState(false);

  useEffect(() => {
    fetchAdminCategories()
      .then((cats) => setCategories(cats || []))
      .catch(() => setCategories([]));
  }, []);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, per_page: 12 };
      if (q.trim()) params.q = q.trim();
      if (category) params.category = category;
      if (isActiveFilter) params.is_active = isActiveFilter;
      const res = await fetchAdminProducts(params);
      setData(res);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load products."));
    } finally {
      setLoading(false);
    }
  }, [q, category, isActiveFilter, page]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  async function handleConfirmToggle() {
    if (!toggleTarget) return;
    setToggling(true);
    const nextActive = !toggleTarget.is_active;
    try {
      await updateAdminProduct(toggleTarget.id, { is_active: nextActive });
      showToast(
        nextActive ? "Product reactivated." : "Product deactivated.",
        "info"
      );
      setToggleTarget(null);
      await loadProducts();
    } catch (err) {
      showToast(getApiErrorMessage(err, "Could not update product."), "error");
    } finally {
      setToggling(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-slate-900">
          Products ({data.total})
        </h2>
        <Link
          to="/admin/products/new"
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          + New Product
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <input
          type="search"
          placeholder="Search name or SKU..."
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter by category"
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All categories</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.slug}>
              {cat.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by active status"
          value={isActiveFilter}
          onChange={(e) => {
            setIsActiveFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">Active & Inactive</option>
          <option value="true">Active only</option>
          <option value="false">Inactive only</option>
        </select>
      </div>

      {loading ? (
        <ListSkeleton rows={4} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadProducts} />
      ) : data.items.length === 0 ? (
        <EmptyState
          title="No products match your filters"
          actionLabel="Create Product"
          actionTo="/admin/products/new"
        />
      ) : (
        <>
          <div className="hidden overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm md:block">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">SKU</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Stock</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((prod) => (
                  <tr key={prod.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <ProductImage
                          src={prod.image_url}
                          alt={prod.name}
                          className="h-10 w-12 shrink-0 rounded bg-slate-100 object-cover"
                        />
                        <div>
                          <div className="font-medium text-slate-900">{prod.name}</div>
                          <div className="text-xs text-slate-500">
                            {prod.category?.name || "—"}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">
                      {prod.sku}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {formatPaise(prod.price_paise)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`font-semibold ${
                          prod.stock <= 5 ? "text-amber-700" : "text-slate-900"
                        }`}
                      >
                        {prod.stock}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          prod.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {prod.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-3">
                        <Link
                          to={`/admin/products/${prod.id}/edit`}
                          state={{ product: prod }}
                          className="font-medium text-indigo-600 hover:underline"
                        >
                          Edit
                        </Link>
                        <button
                          type="button"
                          onClick={() => setStockTarget(prod)}
                          className="font-medium text-slate-700 hover:underline"
                        >
                          Stock
                        </button>
                        <button
                          type="button"
                          onClick={() => setToggleTarget(prod)}
                          className={`font-medium hover:underline ${
                            prod.is_active ? "text-rose-600" : "text-emerald-700"
                          }`}
                        >
                          {prod.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-3 md:hidden">
            {data.items.map((prod) => (
              <div
                key={prod.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-start gap-3">
                  <ProductImage
                    src={prod.image_url}
                    alt={prod.name}
                    className="h-14 w-16 shrink-0 rounded bg-slate-100 object-cover"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-slate-900">{prod.name}</div>
                    <div className="font-mono text-xs text-slate-500">{prod.sku}</div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-sm">
                      <span className="font-bold text-slate-900">
                        {formatPaise(prod.price_paise)}
                      </span>
                      <span className="text-xs text-slate-600">
                        Stock: <strong>{prod.stock}</strong>
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          prod.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {prod.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-3 border-t border-slate-100 pt-3 text-sm">
                  <Link
                    to={`/admin/products/${prod.id}/edit`}
                    state={{ product: prod }}
                    className="font-medium text-indigo-600"
                  >
                    Edit
                  </Link>
                  <button
                    type="button"
                    onClick={() => setStockTarget(prod)}
                    className="font-medium text-slate-700"
                  >
                    Adjust Stock
                  </button>
                  <button
                    type="button"
                    onClick={() => setToggleTarget(prod)}
                    className={`ml-auto font-medium ${
                      prod.is_active ? "text-rose-600" : "text-emerald-700"
                    }`}
                  >
                    {prod.is_active ? "Deactivate" : "Reactivate"}
                  </button>
                </div>
              </div>
            ))}
          </div>

          <Pagination
            page={data.page}
            totalPages={data.total_pages}
            onPageChange={setPage}
          />
        </>
      )}

      <StockAdjustModal
        product={stockTarget}
        onClose={() => setStockTarget(null)}
        onAdjusted={() => loadProducts()}
      />

      <ConfirmModal
        open={Boolean(toggleTarget)}
        title={toggleTarget?.is_active ? "Deactivate Product" : "Reactivate Product"}
        message={
          toggleTarget?.is_active
            ? `Hide "${toggleTarget?.name}" from the public storefront?`
            : `Make "${toggleTarget?.name}" visible on the public storefront again?`
        }
        confirmLabel={toggleTarget?.is_active ? "Deactivate" : "Reactivate"}
        destructive={Boolean(toggleTarget?.is_active)}
        busy={toggling}
        onConfirm={handleConfirmToggle}
        onCancel={() => setToggleTarget(null)}
      />
    </div>
  );
}
