import { useEffect, useState } from "react";
import { adjustAdminProductStock } from "../api/admin";
import { getApiErrorMessage } from "../api/client";
import { useToast } from "../context/ToastContext";

export default function StockAdjustModal({ product, onClose, onAdjusted }) {
  const { showToast } = useToast();
  const [delta, setDelta] = useState("");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setDelta("");
    setReason("");
    setError("");
  }, [product?.id]);

  if (!product) return null;

  const parsedDelta = Number.parseInt(delta, 10);
  const hasValidDelta =
    delta.trim() !== "" &&
    !Number.isNaN(parsedDelta) &&
    parsedDelta !== 0 &&
    String(parsedDelta) === delta.trim().replace(/^\+/, "");
  const previewStock = hasValidDelta ? product.stock + parsedDelta : product.stock;

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (!hasValidDelta) {
      setError("Enter a non-zero whole number (e.g., 10 or -2).");
      return;
    }
    if (previewStock < 0) {
      setError("Stock cannot go below zero.");
      return;
    }
    if (reason.trim().length < 3) {
      setError("Reason must be at least 3 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const updated = await adjustAdminProductStock(product.id, {
        delta: parsedDelta,
        reason: reason.trim(),
      });
      showToast(`Stock updated to ${updated.stock}.`, "success");
      onAdjusted(updated);
      onClose();
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not adjust stock."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="stock-modal-title"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
        <h2 id="stock-modal-title" className="text-lg font-semibold text-slate-900">
          Adjust Stock — {product.name}
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Current stock: <strong className="text-slate-900">{product.stock}</strong>
          {hasValidDelta && (
            <span>
              {" "}
              → New stock:{" "}
              <strong
                className={previewStock < 0 ? "text-rose-700" : "text-indigo-700"}
              >
                {previewStock}
              </strong>
            </span>
          )}
        </p>

        {error && (
          <div
            role="alert"
            className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label
              htmlFor="stock-delta"
              className="block text-sm font-medium text-slate-700"
            >
              Signed Change (e.g., 10 or -2)
            </label>
            <input
              id="stock-delta"
              type="number"
              step="1"
              required
              value={delta}
              onChange={(e) => setDelta(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="stock-reason"
              className="block text-sm font-medium text-slate-700"
            >
              Reason (logged to audit history)
            </label>
            <input
              id="stock-reason"
              type="text"
              required
              minLength={3}
              maxLength={255}
              placeholder="e.g., New shipment received"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? "Updating..." : "Apply Stock Change"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
