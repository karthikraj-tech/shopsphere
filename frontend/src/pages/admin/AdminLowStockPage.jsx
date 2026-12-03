import { useCallback, useEffect, useState } from "react";
import { fetchAdminLowStock } from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import { EmptyState, ErrorState, ListSkeleton } from "../../components/StatusStates";
import StockAdjustModal from "../../components/StockAdjustModal";
import { formatPaise } from "../../utils/currency";

export default function AdminLowStockPage() {
  const [threshold, setThreshold] = useState(5);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [stockTarget, setStockTarget] = useState(null);

  const loadLowStock = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAdminLowStock(threshold);
      setItems(res.items || []);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load low-stock products."));
    } finally {
      setLoading(false);
    }
  }, [threshold]);

  useEffect(() => {
    loadLowStock();
  }, [loadLowStock]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Low Stock Alert</h2>
          <p className="text-sm text-slate-600">
            Products with stock ≤ {threshold}.
          </p>
        </div>

        <div className="flex items-center gap-2 text-sm">
          <label htmlFor="low-stock-threshold" className="font-medium text-slate-700">
            Threshold:
          </label>
          <input
            id="low-stock-threshold"
            type="number"
            min="0"
            max="1000"
            value={threshold}
            onChange={(e) =>
              setThreshold(Math.max(0, Number.parseInt(e.target.value || "0", 10) || 0))
            }
            className="w-20 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
      </div>

      {loading ? (
        <ListSkeleton rows={3} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadLowStock} />
      ) : items.length === 0 ? (
        <EmptyState
          title="All stocked up"
          description={`No products are at or below ${threshold} units.`}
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
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((prod) => (
                  <tr key={prod.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{prod.name}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {prod.sku}
                    </td>
                    <td className="px-4 py-3">{formatPaise(prod.price_paise)}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          prod.stock === 0
                            ? "bg-rose-50 text-rose-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {prod.stock}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setStockTarget(prod)}
                        className="font-medium text-indigo-600 hover:underline"
                      >
                        Restock / Adjust
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-3 md:hidden">
            {items.map((prod) => (
              <div
                key={prod.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{prod.name}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      prod.stock === 0
                        ? "bg-rose-50 text-rose-700"
                        : "bg-amber-50 text-amber-800"
                    }`}
                  >
                    Stock: {prod.stock}
                  </span>
                </div>
                <p className="mt-1 font-mono text-xs text-slate-500">{prod.sku}</p>
                <button
                  type="button"
                  onClick={() => setStockTarget(prod)}
                  className="mt-3 w-full rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-sm font-medium text-indigo-700"
                >
                  Restock / Adjust
                </button>
              </div>
            ))}
          </div>
        </>
      )}

      <StockAdjustModal
        product={stockTarget}
        onClose={() => setStockTarget(null)}
        onAdjusted={() => loadLowStock()}
      />
    </div>
  );
}
