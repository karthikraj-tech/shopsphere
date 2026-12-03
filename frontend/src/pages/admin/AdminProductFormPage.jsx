import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  createAdminProduct,
  fetchAdminCategories,
  fetchAdminProducts,
  updateAdminProduct,
} from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import { ErrorState, ListSkeleton } from "../../components/StatusStates";
import { useToast } from "../../context/ToastContext";
import { paiseToRupeesInput, rupeesInputToPaise } from "../../utils/currency";

export default function AdminProductFormPage() {
  const { productId } = useParams();
  const isEdit = Boolean(productId);
  const location = useLocation();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const [form, setForm] = useState({
    category_id: "",
    name: "",
    slug: "",
    sku: "",
    price_rupees: "",
    stock: "0",
    image_url: "",
    description: "",
    is_active: true,
  });
  const [existingStock, setExistingStock] = useState(null);

  useEffect(() => {
    let active = true;
    async function init() {
      setLoading(true);
      setLoadError("");
      try {
        const cats = await fetchAdminCategories();
        if (!active) return;
        setCategories(cats || []);

        if (isEdit) {
          let product = location.state?.product;
          if (!product) {
            const res = await fetchAdminProducts({ per_page: 50 });
            product = (res.items || []).find(
              (item) => String(item.id) === String(productId)
            );
          }
          if (!product) {
            if (active) setLoadError("Product not found.");
            return;
          }
          if (!active) return;
          setExistingStock(product.stock);
          setForm({
            category_id: String(product.category_id),
            name: product.name,
            slug: product.slug,
            sku: product.sku,
            price_rupees: paiseToRupeesInput(product.price_paise),
            stock: String(product.stock),
            image_url: product.image_url || "",
            description: product.description || "",
            is_active: Boolean(product.is_active),
          });
        } else if (cats && cats.length > 0) {
          setForm((prev) => ({ ...prev, category_id: String(cats[0].id) }));
        }
      } catch (err) {
        if (active) setLoadError(getApiErrorMessage(err, "Could not load form."));
      } finally {
        if (active) setLoading(false);
      }
    }
    init();
    return () => {
      active = false;
    };
  }, [isEdit, location.state, productId]);

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError("");

    const pricePaise = rupeesInputToPaise(form.price_rupees);
    if (!pricePaise || pricePaise <= 0) {
      setFormError("Price must be greater than ₹0.00.");
      return;
    }

    const payload = {
      category_id: Number(form.category_id),
      name: form.name.trim(),
      sku: form.sku.trim().toUpperCase(),
      price_paise: pricePaise,
      image_url: form.image_url.trim() || null,
      description: form.description.trim(),
      is_active: form.is_active,
    };
    if (form.slug.trim()) {
      payload.slug = form.slug.trim().toLowerCase();
    }

    setSubmitting(true);
    try {
      if (isEdit) {
        // Never send stock in PATCH product edits; stock uses /stock endpoint.
        await updateAdminProduct(productId, payload);
        showToast("Product updated.", "success");
      } else {
        const initialStock = Number.parseInt(form.stock, 10);
        if (Number.isNaN(initialStock) || initialStock < 0) {
          setFormError("Initial stock must be 0 or greater.");
          setSubmitting(false);
          return;
        }
        payload.stock = initialStock;
        await createAdminProduct(payload);
        showToast("Product created.", "success");
      }
      navigate("/admin");
    } catch (err) {
      setFormError(getApiErrorMessage(err, "Could not save product."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <ListSkeleton rows={3} />;
  if (loadError) return <ErrorState message={loadError} />;

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">
          {isEdit ? "Edit Product" : "New Product"}
        </h2>
        <Link to="/admin" className="text-sm font-medium text-indigo-600 hover:underline">
          ← Back to Products
        </Link>
      </div>

      {formError && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
        >
          {formError}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="prod-category"
              className="block text-sm font-medium text-slate-700"
            >
              Category
            </label>
            <select
              id="prod-category"
              required
              value={form.category_id}
              onChange={(e) => setForm({ ...form, category_id: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                  {!cat.is_active ? " (Inactive)" : ""}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="prod-sku"
              className="block text-sm font-medium text-slate-700"
            >
              SKU
            </label>
            <input
              id="prod-sku"
              type="text"
              required
              value={form.sku}
              onChange={(e) => setForm({ ...form, sku: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
        </div>

        <div>
          <label htmlFor="prod-name" className="block text-sm font-medium text-slate-700">
            Product Name
          </label>
          <input
            id="prod-name"
            type="text"
            required
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="prod-price"
              className="block text-sm font-medium text-slate-700"
            >
              Price (₹ Rupees)
            </label>
            <input
              id="prod-price"
              type="number"
              step="0.01"
              min="0.01"
              required
              value={form.price_rupees}
              onChange={(e) => setForm({ ...form, price_rupees: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          {!isEdit ? (
            <div>
              <label
                htmlFor="prod-stock"
                className="block text-sm font-medium text-slate-700"
              >
                Initial Stock
              </label>
              <input
                id="prod-stock"
                type="number"
                min="0"
                step="1"
                required
                value={form.stock}
                onChange={(e) => setForm({ ...form, stock: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          ) : (
            <div>
              <span className="block text-sm font-medium text-slate-700">
                Current Stock
              </span>
              <p className="mt-2 text-sm text-slate-600">
                <strong>{existingStock}</strong> (use Stock Adjustment on the products
                list to change)
              </p>
            </div>
          )}
        </div>

        <div>
          <label htmlFor="prod-slug" className="block text-sm font-medium text-slate-700">
            Slug (optional — auto-generated if blank)
          </label>
          <input
            id="prod-slug"
            type="text"
            value={form.slug}
            onChange={(e) => setForm({ ...form, slug: e.target.value })}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
          />
        </div>

        <div>
          <label htmlFor="prod-img" className="block text-sm font-medium text-slate-700">
            Image URL (https://... or /images/...)
          </label>
          <input
            id="prod-img"
            type="text"
            placeholder="/images/demo/electronics.svg"
            value={form.image_url}
            onChange={(e) => setForm({ ...form, image_url: e.target.value })}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label htmlFor="prod-desc" className="block text-sm font-medium text-slate-700">
            Description
          </label>
          <textarea
            id="prod-desc"
            rows={3}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={form.is_active}
            onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600"
          />
          <span>Active (visible on storefront)</span>
        </label>

        <div className="flex flex-wrap gap-3 pt-2">
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {submitting
              ? "Saving..."
              : isEdit
              ? "Save Changes"
              : "Create Product"}
          </button>
          <Link
            to="/admin"
            className="rounded-lg border border-slate-300 px-5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
