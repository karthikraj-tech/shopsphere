import { useCallback, useEffect, useState } from "react";
import {
  createAdminCategory,
  fetchAdminCategories,
  updateAdminCategory,
} from "../../api/admin";
import { getApiErrorMessage } from "../../api/client";
import ConfirmModal from "../../components/ConfirmModal";
import { EmptyState, ErrorState, ListSkeleton } from "../../components/StatusStates";
import { useToast } from "../../context/ToastContext";

export default function AdminCategoriesPage() {
  const { showToast } = useToast();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ name: "", slug: "", description: "" });
  const [saving, setSaving] = useState(false);

  const [toggleTarget, setToggleTarget] = useState(null);
  const [toggling, setToggling] = useState(false);

  const loadCategories = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const list = await fetchAdminCategories();
      setCategories(list || []);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load categories."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCategories();
  }, [loadCategories]);

  function openNew() {
    setEditingId(null);
    setForm({ name: "", slug: "", description: "" });
    setShowForm(true);
  }

  function openEdit(cat) {
    setEditingId(cat.id);
    setForm({
      name: cat.name,
      slug: cat.slug,
      description: cat.description || "",
    });
    setShowForm(true);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
    };
    if (form.slug.trim()) payload.slug = form.slug.trim().toLowerCase();

    try {
      if (editingId) {
        await updateAdminCategory(editingId, payload);
        showToast("Category updated.", "success");
      } else {
        await createAdminCategory(payload);
        showToast("Category created.", "success");
      }
      setShowForm(false);
      await loadCategories();
    } catch (err) {
      showToast(getApiErrorMessage(err, "Could not save category."), "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleConfirmToggle() {
    if (!toggleTarget) return;
    setToggling(true);
    const nextActive = !toggleTarget.is_active;
    try {
      await updateAdminCategory(toggleTarget.id, { is_active: nextActive });
      showToast(
        nextActive ? "Category reactivated." : "Category deactivated.",
        "info"
      );
      setToggleTarget(null);
      await loadCategories();
    } catch (err) {
      showToast(getApiErrorMessage(err, "Could not update category."), "error");
    } finally {
      setToggling(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-slate-900">
          Categories ({categories.length})
        </h2>
        <button
          type="button"
          onClick={openNew}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          + New Category
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <h3 className="text-base font-semibold text-slate-900">
            {editingId ? "Edit Category" : "Create Category"}
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input
              required
              placeholder="Category Name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Slug (optional)"
              value={form.slug}
              onChange={(e) => setForm({ ...form, slug: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
          <input
            placeholder="Description (optional)"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {saving ? "Saving..." : "Save Category"}
            </button>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <ListSkeleton rows={3} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadCategories} />
      ) : categories.length === 0 ? (
        <EmptyState title="No categories yet" actionLabel="Create Category" onAction={openNew} />
      ) : (
        <>
          <div className="hidden overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm md:block">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Slug</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {categories.map((cat) => (
                  <tr key={cat.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{cat.name}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {cat.slug}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          cat.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {cat.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-3">
                        <button
                          type="button"
                          onClick={() => openEdit(cat)}
                          className="font-medium text-indigo-600 hover:underline"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => setToggleTarget(cat)}
                          className={`font-medium hover:underline ${
                            cat.is_active ? "text-rose-600" : "text-emerald-700"
                          }`}
                        >
                          {cat.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-3 md:hidden">
            {categories.map((cat) => (
              <div
                key={cat.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{cat.name}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                      cat.is_active
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {cat.is_active ? "Active" : "Inactive"}
                  </span>
                </div>
                <p className="mt-1 font-mono text-xs text-slate-500">{cat.slug}</p>
                <div className="mt-3 flex gap-4 border-t border-slate-100 pt-2 text-sm">
                  <button
                    type="button"
                    onClick={() => openEdit(cat)}
                    className="font-medium text-indigo-600"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => setToggleTarget(cat)}
                    className={`ml-auto font-medium ${
                      cat.is_active ? "text-rose-600" : "text-emerald-700"
                    }`}
                  >
                    {cat.is_active ? "Deactivate" : "Reactivate"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <ConfirmModal
        open={Boolean(toggleTarget)}
        title={toggleTarget?.is_active ? "Deactivate Category" : "Reactivate Category"}
        message={
          toggleTarget?.is_active
            ? `Deactivating "${toggleTarget?.name}" hides it and its products from the public storefront.`
            : `Reactivate "${toggleTarget?.name}"?`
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
